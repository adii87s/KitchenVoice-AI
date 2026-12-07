"""Evidence-first review analysis, dish performance, and recurring food-quality issues."""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from typing import Any

import pandas as pd

THEME_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Taste & food quality": ("taste", "tasty", "delicious", "flavour", "flavor", "spicy", "bland", "fresh", "stale", "homemade", "home made", "quality", "sauce", "masala", "salt", "salty", "seasoning", "oily", "greasy", "burnt", "undercooked"),
    "Packaging": ("packaging", "packed", "packing", "container", "sealed", "leak", "leaked", "spill", "spilled", "box", "cutlery"),
    "Delivery experience": ("delivery", "delivered", "late", "delay", "delayed", "rider", "courier", "arrived", "arrival", "on time"),
    "Portion size": ("portion", "quantity", "qty", "enough", "small", "less food", "serving", "filling", "hungry"),
    "Price & value": ("price", "pricing", "expensive", "costly", "cheap", "value", "worth", "money", "overpriced", "affordable"),
    "Service & experience": ("service", "staff", "polite", "rude", "response", "support", "order", "experience", "repeat", "again", "recommend"),
    "Temperature on arrival": ("cold", "warm", "hot", "temperature", "heated", "heat", "soggy"),
}

POSITIVE_WORDS = {"amazing", "awesome", "best", "delicious", "excellent", "fresh", "good", "great", "loved", "love", "perfect", "tasty", "wonderful", "yummy"}
NEGATIVE_WORDS = {"bad", "bland", "cold", "disappointed", "disappointing", "expensive", "late", "leak", "leaked", "less", "poor", "rude", "small", "stale", "waste", "worst"}

# These issue labels describe problems, rather than merely topics mentioned.
ISSUE_PATTERNS: dict[str, tuple[str, ...]] = {
    "Too salty": ("too salty", "very salty", "over salted", "oversalted", "excess salt", "excessive salt", "less salt", "too much salt", "salty"),
    "Needs more salt": ("needs more salt", "need more salt", "not enough salt", "no salt", "under salted", "undersalted", "saltless", "not salty enough", "lacks salt", "add salt"),
    "Too spicy": ("too spicy", "very spicy", "overly spicy", "too much chilli", "too much chili"),
    "Needs more spice": ("not spicy enough", "not spicy", "too mild", "needs more spice", "bland spice"),
    "Bland / weak seasoning": ("bland", "no flavour", "no flavor", "lacks flavour", "lacks flavor", "needs seasoning", "tasteless", "not seasoned"),
    "Too oily / greasy": ("too oily", "oily", "greasy", "too much oil", "excess oil"),
    "Food arrived cold": ("arrived cold", "food was cold", "food arrived cold", "got cold", "was cold", "not hot"),
    "Stale / not fresh": ("stale", "not fresh", "old ingredients", "smelled off", "smells off"),
    "Undercooked / overcooked": ("undercooked", "under cooked", "raw inside", "overcooked", "over cooked", "burnt", "burned"),
    "Small portion": ("small portion", "portion was small", "portion size felt small", "portion size was small", "quantity was less", "less quantity", "not enough quantity", "too little food", "serving was small", "expected more quantity", "expected more food"),
    "Poor value / expensive": ("too expensive", "very expensive", "overpriced", "not worth the price", "not worth the cost", "costly for", "price is high", "expensive for"),
    "Packaging leak / damage": ("packaging leaked", "container leaked", "box leaked", "leaked in the bag", "spilled in the bag", "lid opened", "container opened", "packaging could be stronger"),
    "Late delivery": ("delivery was late", "delivered late", "arrived late", "delivery delayed", "delivery was delayed", "late delivery", "delay again", "almost an hour late"),
}

ISSUE_ACTIONS: dict[str, str] = {
    "Too salty": "Check the salt measurement for this dish, standardise the recipe by batch size, and add a taste-check before packing. Do not change every menu item based on one dish's feedback.",
    "Needs more salt": "Standardise seasoning and add a final taste-check for this dish. Compare feedback across cooks and batches before changing the recipe.",
    "Too spicy": "Record chilli quantity and spice level per batch. Consider a clearly labelled mild option if customers repeatedly ask for less heat.",
    "Needs more spice": "Check spice consistency against the recipe and ask whether customers want a stronger default or an optional spice level.",
    "Bland / weak seasoning": "Review the seasoning sequence and ingredient freshness for this dish; test a controlled recipe adjustment before changing the full batch.",
    "Too oily / greasy": "Measure oil per batch and review the cooking/draining process. Compare the affected dish and shift rather than applying a kitchen-wide change.",
    "Food arrived cold": "Review dispatch-to-handover time, insulation and packaging vents. Separate kitchen temperature problems from delivery transit problems.",
    "Stale / not fresh": "Check ingredient storage, prep dates and batch rotation immediately. Treat food-safety concerns seriously and investigate the affected batch.",
    "Undercooked / overcooked": "Review cooking time, temperature and batch size; add a consistent doneness check before dispatch.",
    "Small portion": "Measure the served portion against the intended recipe weight and compare value feedback before changing prices.",
    "Poor value / expensive": "Compare price comments with portion size and perceived quality for this dish. Test portion clarity or bundle options before reducing prices.",
    "Packaging leak / damage": "Run a leak test with the actual dish, check lid fit and bag handling, and change the container only after verifying the failure point.",
    "Late delivery": "Compare preparation completion time with pickup time and review peak-hour dispatch handoff. Do not promise a delivery time the kitchen cannot control.",
}


def _find_column(columns: list[str], candidates: tuple[str, ...]) -> str | None:
    normalized = {str(col).strip().lower().replace(" ", "_"): str(col) for col in columns}
    for candidate in candidates:
        if candidate in normalized:
            return normalized[candidate]
    return None


def _matches(text: str, phrase: str) -> bool:
    phrase = phrase.strip().lower()
    if not phrase:
        return False
    if " " in phrase:
        return phrase in text
    return re.search(rf"\b{re.escape(phrase)}\b", text) is not None


def clean_reviews(raw: pd.DataFrame) -> pd.DataFrame:
    """Normalize uploaded review data and remove exact review/rating duplicates."""
    if raw is None or raw.empty:
        raise ValueError("The uploaded file contains no review rows.")
    review_col = _find_column(list(raw.columns), ("review", "review_text", "text", "comment", "comments", "feedback"))
    if review_col is None:
        raise ValueError("Could not find a review-text column. Name it Review, review_text, text, or comment.")

    rating_col = _find_column(list(raw.columns), ("rating", "stars", "score"))
    date_col = _find_column(list(raw.columns), ("date", "review_date", "created_at"))
    source_col = _find_column(list(raw.columns), ("source", "platform"))
    item_col = _find_column(list(raw.columns), ("item", "dish", "product", "menu_item"))

    frame = pd.DataFrame(index=raw.index)
    frame["review"] = raw[review_col].fillna("").astype(str).str.strip()
    frame = frame[frame["review"].str.len() > 0].copy()
    if frame.empty:
        raise ValueError("No non-empty review text was found.")

    frame["rating"] = pd.to_numeric(raw.loc[frame.index, rating_col], errors="coerce") if rating_col else float("nan")
    frame.loc[~frame["rating"].between(1, 5), "rating"] = float("nan")
    frame["date"] = pd.to_datetime(raw.loc[frame.index, date_col], errors="coerce") if date_col else pd.NaT
    frame["source"] = raw.loc[frame.index, source_col].fillna("Not specified").astype(str) if source_col else "Not specified"
    frame["item"] = raw.loc[frame.index, item_col].fillna("Not specified").astype(str).str.strip() if item_col else "Not specified"
    frame.loc[frame["item"].eq(""), "item"] = "Not specified"

    frame["_dedupe_key"] = frame["review"].str.lower().str.replace(r"\s+", " ", regex=True)
    before = len(frame)
    frame = frame.drop_duplicates(subset=["_dedupe_key", "rating"], keep="first").drop(columns="_dedupe_key")
    frame = frame.reset_index(drop=True)
    frame["review_id"] = [
        "R" + hashlib.sha256(f"{text.lower()}|{rating}|{item}".encode("utf-8")).hexdigest()[:10]
        for text, rating, item in zip(frame["review"], frame["rating"], frame["item"])
    ]
    frame.attrs["duplicates_removed"] = before - len(frame)
    frame.attrs["rows_received"] = len(raw)
    frame.attrs["rows_usable"] = len(frame)
    return frame


def classify_sentiment(review: str, rating: Any = None) -> str:
    """Use valid star rating first; otherwise use a small inspectable lexicon."""
    try:
        numeric_rating = float(rating)
    except (TypeError, ValueError):
        numeric_rating = None
    if numeric_rating is not None and 1 <= numeric_rating <= 5:
        if numeric_rating >= 4:
            return "Positive"
        if numeric_rating <= 2:
            return "Negative"
        return "Neutral"
    words = re.findall(r"[a-z']+", str(review).lower())
    positive = sum(word in POSITIVE_WORDS for word in words)
    negative = sum(word in NEGATIVE_WORDS for word in words)
    if positive > negative:
        return "Positive"
    if negative > positive:
        return "Negative"
    return "Neutral"


def classify_themes(review: str) -> list[str]:
    text = str(review).lower()
    themes = [theme for theme, keywords in THEME_KEYWORDS.items() if any(_matches(text, word) for word in keywords)]
    return themes or ["General feedback"]


def classify_issues(review: str) -> list[str]:
    """Extract specific problem statements; positive mentions are not counted as defects."""
    text = re.sub(r"\s+", " ", str(review).lower()).strip()
    issues: list[str] = []
    for issue, phrases in ISSUE_PATTERNS.items():
        for phrase in phrases:
            if not _matches(text, phrase):
                continue
            if issue == "Too salty" and re.search(r"\b(not|never|hardly)\s+(very\s+)?(too\s+)?salty\b", text):
                continue
            if issue == "Needs more spice" and re.search(r"\b(not|never)\s+too\s+mild\b", text):
                continue
            issues.append(issue)
            break
    return issues


def analyze_reviews(cleaned: pd.DataFrame) -> pd.DataFrame:
    if cleaned is None or cleaned.empty:
        raise ValueError("There are no reviews to analyse.")
    result = cleaned.copy()
    result["sentiment"] = [classify_sentiment(review, rating) for review, rating in zip(result["review"], result["rating"])]
    result["themes"] = result["review"].apply(classify_themes)
    result["theme_labels"] = result["themes"].apply(lambda values: ", ".join(values))
    result["issues"] = result["review"].apply(classify_issues)
    result["issue_labels"] = result["issues"].apply(lambda values: ", ".join(values))
    return result


def theme_summary(analysed: pd.DataFrame) -> pd.DataFrame:
    if analysed.empty:
        return pd.DataFrame(columns=["theme", "reviews", "positive", "negative", "avg_rating", "positive_share", "negative_share"])
    expanded = analysed[["review_id", "rating", "sentiment", "themes"]].explode("themes")
    summary = expanded.groupby("themes", dropna=False).agg(
        reviews=("review_id", "nunique"),
        positive=("sentiment", lambda values: int((values == "Positive").sum())),
        negative=("sentiment", lambda values: int((values == "Negative").sum())),
        avg_rating=("rating", "mean"),
    ).reset_index().rename(columns={"themes": "theme"})
    summary["positive_share"] = (summary["positive"] / summary["reviews"] * 100).round(1)
    summary["negative_share"] = (summary["negative"] / summary["reviews"] * 100).round(1)
    return summary.sort_values(["reviews", "theme"], ascending=[False, True]).reset_index(drop=True)


def sentiment_counts(analysed: pd.DataFrame) -> dict[str, int]:
    counts = Counter(analysed["sentiment"].tolist())
    return {key: int(counts.get(key, 0)) for key in ("Positive", "Neutral", "Negative")}


def product_summary(analysed: pd.DataFrame, min_reviews: int = 3) -> pd.DataFrame:
    """Rank menu items using review count, rating and positive-share context."""
    columns = ["product", "reviews", "rated_reviews", "avg_rating", "positive_reviews", "positive_share", "negative_reviews", "negative_share", "status"]
    if analysed.empty or "item" not in analysed:
        return pd.DataFrame(columns=columns)
    rows = []
    for product, group in analysed.groupby("item", dropna=False):
        ratings = group["rating"].dropna()
        count = len(group)
        positive = int((group["sentiment"] == "Positive").sum())
        negative = int((group["sentiment"] == "Negative").sum())
        avg = float(ratings.mean()) if len(ratings) else float("nan")
        positive_share = positive / count
        negative_share = negative / count
        if count < min_reviews:
            status = "Small sample"
        elif (not pd.isna(avg) and avg < 3.2) or negative_share >= 0.40:
            status = "Needs attention"
        elif not pd.isna(avg) and avg >= 4.2 and positive_share >= 0.65:
            status = "Well received"
        else:
            status = "Mixed feedback"
        rows.append({
            "product": str(product), "reviews": count, "rated_reviews": int(len(ratings)),
            "avg_rating": round(avg, 2) if not pd.isna(avg) else float("nan"),
            "positive_reviews": positive, "positive_share": round(positive_share * 100, 1),
            "negative_reviews": negative, "negative_share": round(negative_share * 100, 1),
            "status": status,
        })
    return pd.DataFrame(rows, columns=columns).sort_values(
        ["avg_rating", "positive_share", "reviews"], ascending=[False, False, False], na_position="last"
    ).reset_index(drop=True)


def best_product(analysed: pd.DataFrame, min_reviews: int = 3) -> dict[str, Any] | None:
    """Return the strongest rated menu item only when its evidence base is large enough."""
    products = product_summary(analysed, min_reviews=min_reviews)
    eligible = products[(products["reviews"] >= min_reviews) & (products["rated_reviews"] >= min_reviews) & products["avg_rating"].notna()]
    if eligible.empty:
        return None
    return eligible.iloc[0].to_dict()


def issue_summary(analysed: pd.DataFrame) -> pd.DataFrame:
    """Count issue mentions as unique reviews, including affected dish names."""
    records = []
    for _, row in analysed.iterrows():
        for issue in row.get("issues", []):
            records.append({"review_id": row["review_id"], "issue": issue, "product": row.get("item", "Not specified"), "review": row["review"]})
    if not records:
        return pd.DataFrame(columns=["issue", "reviews", "products", "examples"])
    expanded = pd.DataFrame(records).drop_duplicates(["review_id", "issue"])
    grouped = []
    for issue, group in expanded.groupby("issue"):
        product_counts = group["product"].value_counts()
        grouped.append({
            "issue": issue,
            "reviews": int(group["review_id"].nunique()),
            "products": ", ".join(f"{name} ({count})" for name, count in product_counts.items()),
            "examples": group["review"].head(4).tolist(),
        })
    return pd.DataFrame(grouped).sort_values(["reviews", "issue"], ascending=[False, True]).reset_index(drop=True)


def product_issue_summary(analysed: pd.DataFrame, product: str | None = None) -> pd.DataFrame:
    records = []
    for _, row in analysed.iterrows():
        if product and row.get("item") != product:
            continue
        for issue in row.get("issues", []):
            records.append({"product": row.get("item", "Not specified"), "issue": issue, "review_id": row["review_id"], "review": row["review"]})
    if not records:
        return pd.DataFrame(columns=["product", "issue", "reviews", "examples"])
    expanded = pd.DataFrame(records).drop_duplicates(["product", "issue", "review_id"])
    rows = []
    for (product_name, issue), group in expanded.groupby(["product", "issue"]):
        rows.append({"product": product_name, "issue": issue, "reviews": group["review_id"].nunique(), "examples": group["review"].head(4).tolist()})
    return pd.DataFrame(rows).sort_values(["reviews", "product"], ascending=[False, True]).reset_index(drop=True)


def improvement_recommendations(analysed: pd.DataFrame, min_mentions: int = 2) -> list[dict[str, Any]]:
    """Turn repeated, observed problems into testable kitchen actions."""
    rows = product_issue_summary(analysed)
    recommendations = []
    total = max(len(analysed), 1)
    for _, row in rows.iterrows():
        count = int(row["reviews"])
        if count < min_mentions:
            continue
        issue = str(row["issue"])
        recommendations.append({
            "product": str(row["product"]),
            "issue": issue,
            "reviews": count,
            "share": round(count / total * 100, 1),
            "priority": "High" if count >= 4 or count / total >= 0.12 else "Medium",
            "action": ISSUE_ACTIONS.get(issue, "Inspect the supporting reviews and test a small, measured change."),
            "evidence": row["examples"],
        })
    return sorted(recommendations, key=lambda item: (item["priority"] != "High", -item["reviews"], item["product"]))


POSITIVE_ASPECT_PATTERNS: dict[str, tuple[str, ...]] = {
    "Food taste & freshness": ("delicious", "tasty", "great taste", "fresh ingredients", "homemade taste", "homemade flavour", "homemade flavor", "balanced flavour", "balanced flavor", "loved the flavour", "loved the flavor", "full of flavour", "full of flavor"),
    "Seasoning balance": ("salt level was perfect", "seasoning was perfect", "perfectly seasoned", "well seasoned", "spice level was perfect"),
    "Packaging quality": ("packaging was neat", "nicely packed", "packed well", "sealed well", "clean container", "containers were properly sealed", "packaging was excellent"),
    "Portion satisfaction": ("generous portion", "generous serving", "good portion", "good quantity", "enough quantity", "portion size was filling", "filling portion"),
    "Value for money": ("worth the money", "worth the price", "good value", "price felt fair", "fair price", "value for money", "affordable"),
    "Helpful service": ("helpful staff", "staff was helpful", "staff were helpful", "polite service", "great service", "resolved my issue", "responded politely"),
    "Delivery experience": ("arrived on time", "delivered on time", "quick delivery", "delivery was quick", "came on time"),
}


def classify_positive_aspects(review: str) -> list[str]:
    """Find explicit praise phrases; do not infer praise from a high star rating alone."""
    text = re.sub(r"\\s+", " ", str(review).lower()).strip()
    problems = set(classify_issues(text))
    aspect_blockers = {
        "Food taste & freshness": {"Too salty", "Needs more salt", "Too spicy", "Needs more spice", "Bland / weak seasoning", "Too oily / greasy", "Stale / not fresh", "Undercooked / overcooked"},
        "Packaging quality": {"Packaging leak / damage"},
        "Portion satisfaction": {"Small portion"},
        "Value for money": {"Poor value / expensive"},
        "Delivery experience": {"Late delivery", "Food arrived cold"},
    }
    aspects = []
    for aspect, phrases in POSITIVE_ASPECT_PATTERNS.items():
        if problems.intersection(aspect_blockers.get(aspect, set())):
            continue
        if any(_matches(text, phrase) for phrase in phrases):
            aspects.append(aspect)
    return aspects


def product_strength_summary(analysed: pd.DataFrame) -> pd.DataFrame:
    """Summarise explicit customer praise per dish, with review evidence."""
    records = []
    for _, row in analysed.iterrows():
        rating = row.get("rating")
        is_positive = (not pd.isna(rating) and float(rating) >= 4) or (pd.isna(rating) and row.get("sentiment") == "Positive")
        if not is_positive:
            continue
        for aspect in classify_positive_aspects(row["review"]):
            records.append({"product": row.get("item", "Not specified"), "aspect": aspect, "review_id": row["review_id"], "review": row["review"]})
    if not records:
        return pd.DataFrame(columns=["product", "aspect", "reviews", "examples"])
    frame = pd.DataFrame(records).drop_duplicates(["product", "aspect", "review_id"])
    result = []
    for (product, aspect), group in frame.groupby(["product", "aspect"]):
        result.append({"product": product, "aspect": aspect, "reviews": int(group["review_id"].nunique()), "examples": group["review"].head(3).tolist()})
    return pd.DataFrame(result).sort_values(["product", "reviews", "aspect"], ascending=[True, False, True]).reset_index(drop=True)


def build_insights(analysed: pd.DataFrame) -> list[dict[str, Any]]:
    total = len(analysed)
    summary = theme_summary(analysed)
    insights: list[dict[str, Any]] = []
    if total == 0:
        return insights

    top_theme = summary[summary["theme"] != "General feedback"].head(1)
    if not top_theme.empty:
        row = top_theme.iloc[0]
        evidence = analysed[analysed["themes"].apply(lambda tags: row["theme"] in tags)].head(3)
        insights.append({
            "id": "most-mentioned-theme", "title": f"{row['theme']} is the most discussed theme",
            "finding": f"{int(row['reviews'])} of {total} reviews mention {str(row['theme']).lower()} ({row['reviews'] / total * 100:.1f}%). This measures discussion frequency, not customer preference by itself.",
            "theme": str(row["theme"]), "evidence_count": int(row["reviews"]), "evidence": evidence["review"].tolist(),
        })

    delivery_reviews = analysed[analysed["themes"].apply(lambda tags: "Delivery experience" in tags)]
    if len(delivery_reviews) >= 3:
        high = delivery_reviews[delivery_reviews["rating"].ge(4)]
        low = delivery_reviews[delivery_reviews["rating"].le(2)]
        if len(high) and len(low):
            evidence = pd.concat([high.head(2), low.head(2)])
            insights.append({
                "id": "delivery-mixed-experience", "title": "Delivery feedback is mixed across ratings",
                "finding": f"Among {len(delivery_reviews)} delivery-related reviews, {len(high)} have ratings of 4–5 and {len(low)} have ratings of 1–2. Check the examples to separate food quality from delivery experience.",
                "theme": "Delivery experience", "evidence_count": int(len(delivery_reviews)), "evidence": evidence["review"].tolist(),
            })

    for recommendation in improvement_recommendations(analysed, min_mentions=2)[:4]:
        examples = recommendation["evidence"]
        insights.append({
            "id": f"issue-{recommendation['product']}-{recommendation['issue']}".lower().replace(" ", "-"),
            "title": f"{recommendation['issue']} is recurring for {recommendation['product']}",
            "finding": f"{recommendation['reviews']} reviews mention this issue for {recommendation['product']}. Suggested next step: {recommendation['action']}",
            "theme": recommendation["issue"], "evidence_count": recommendation["reviews"], "evidence": examples,
        })

    rated = analysed["rating"].dropna()
    positive_pct = round((analysed["sentiment"] == "Positive").mean() * 100, 1)
    if len(rated):
        insights.append({
            "id": "rating-overview", "title": "Overall rating snapshot",
            "finding": f"The mean rating is {rated.mean():.2f}/5 across {len(rated)} reviews with valid ratings. {positive_pct:.1f}% of all reviews are classified positive using ratings where available.",
            "theme": "Overall", "evidence_count": int(len(rated)), "evidence": analysed[analysed["rating"].notna()]["review"].head(3).tolist(),
        })
    if not insights:
        insights.append({
            "id": "small-sample", "title": "Small sample: inspect individual reviews first",
            "finding": f"Only {total} reviews are available. Treat patterns as early signals, not stable customer preferences.",
            "theme": "Overall", "evidence_count": total, "evidence": analysed["review"].head(3).tolist(),
        })
    return insights
