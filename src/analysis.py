"""Transparent, evidence-first review analysis for KitchenVoice AI.

The deterministic analyser intentionally keeps simple, inspectable rules. It is
not presented as a trained machine-learning model. LLM summaries are optional
and are kept separate from counts and classifications computed by Python.
"""

from __future__ import annotations

import re
import hashlib
from collections import Counter
from typing import Any

import pandas as pd

THEME_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Taste & food quality": (
        "taste", "tasty", "delicious", "flavour", "flavor", "spicy", "bland",
        "fresh", "stale", "homemade", "home made", "quality", "sauce", "masala",
    ),
    "Packaging": (
        "packaging", "packed", "packing", "container", "sealed", "leak", "leaked",
        "spill", "spilled", "box", "cutlery",
    ),
    "Delivery experience": (
        "delivery", "delivered", "late", "delay", "delayed", "rider", "courier",
        "arrived", "arrival", "on time",
    ),
    "Portion size": (
        "portion", "quantity", "qty", "enough", "small", "less food", "serving",
        "filling", "hungry",
    ),
    "Price & value": (
        "price", "pricing", "expensive", "costly", "cheap", "value", "worth",
        "money", "overpriced", "affordable",
    ),
    "Service & experience": (
        "service", "staff", "polite", "rude", "response", "support", "order",
        "experience", "repeat", "again", "recommend",
    ),
    "Temperature on arrival": (
        "cold", "warm", "hot", "temperature", "heated", "heat", "soggy",
    ),
}

POSITIVE_WORDS = {
    "amazing", "awesome", "best", "delicious", "excellent", "fresh", "good",
    "great", "loved", "love", "perfect", "tasty", "wonderful", "yummy",
}
NEGATIVE_WORDS = {
    "bad", "bland", "cold", "disappointed", "disappointing", "expensive",
    "late", "leak", "leaked", "less", "poor", "rude", "small", "stale",
    "waste", "worst",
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
    """Normalize a review dataframe and remove exact duplicate review rows.

    Required input: a review/text/comment column. Rating is optional, but when
    present it must be numeric and within the 1–5 range.
    """
    if raw is None or raw.empty:
        raise ValueError("The uploaded file contains no review rows.")

    review_col = _find_column(
        list(raw.columns),
        ("review", "review_text", "text", "comment", "comments", "feedback"),
    )
    if review_col is None:
        raise ValueError(
            "Could not find a review-text column. Name it Review, review_text, text, or comment."
        )

    rating_col = _find_column(list(raw.columns), ("rating", "stars", "score"))
    date_col = _find_column(list(raw.columns), ("date", "review_date", "created_at"))
    source_col = _find_column(list(raw.columns), ("source", "platform"))
    item_col = _find_column(list(raw.columns), ("item", "dish", "product", "menu_item"))

    frame = pd.DataFrame()
    frame["review"] = raw[review_col].fillna("").astype(str).str.strip()
    frame = frame[frame["review"].str.len() > 0].copy()
    if frame.empty:
        raise ValueError("No non-empty review text was found.")

    frame["rating"] = pd.to_numeric(raw.loc[frame.index, rating_col], errors="coerce") if rating_col else pd.NA
    frame.loc[~frame["rating"].between(1, 5), "rating"] = pd.NA
    frame["date"] = pd.to_datetime(raw.loc[frame.index, date_col], errors="coerce") if date_col else pd.NaT
    frame["source"] = raw.loc[frame.index, source_col].fillna("Not specified").astype(str) if source_col else "Not specified"
    frame["item"] = raw.loc[frame.index, item_col].fillna("Not specified").astype(str) if item_col else "Not specified"

    frame["_dedupe_key"] = frame["review"].str.lower().str.replace(r"\s+", " ", regex=True)
    before = len(frame)
    frame = frame.drop_duplicates(subset=["_dedupe_key", "rating"], keep="first").drop(columns="_dedupe_key")
    frame = frame.reset_index(drop=True)
    frame["review_id"] = [
        "R" + hashlib.sha256(text.lower().encode("utf-8")).hexdigest()[:10]
        for text in frame["review"]
    ]
    frame.attrs["duplicates_removed"] = before - len(frame)
    return frame


def classify_sentiment(review: str, rating: Any = None) -> str:
    """Use rating when valid; otherwise use a small transparent word lexicon."""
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
    themes = [
        theme
        for theme, keywords in THEME_KEYWORDS.items()
        if any(_matches(text, keyword) for keyword in keywords)
    ]
    return themes or ["General feedback"]


def analyze_reviews(cleaned: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with sentiment and multi-label theme classifications."""
    if cleaned is None or cleaned.empty:
        raise ValueError("There are no reviews to analyse.")
    result = cleaned.copy()
    result["sentiment"] = [
        classify_sentiment(review, rating)
        for review, rating in zip(result["review"], result["rating"])
    ]
    result["themes"] = result["review"].apply(classify_themes)
    result["theme_labels"] = result["themes"].apply(lambda values: ", ".join(values))
    return result


def theme_summary(analysed: pd.DataFrame) -> pd.DataFrame:
    """Aggregate themes; counts are unique review counts per theme."""
    if analysed.empty:
        return pd.DataFrame(columns=["theme", "reviews", "positive", "negative", "avg_rating"])
    expanded = analysed[["review_id", "rating", "sentiment", "themes"]].explode("themes")
    summary = (
        expanded.groupby("themes", dropna=False)
        .agg(
            reviews=("review_id", "nunique"),
            positive=("sentiment", lambda values: int((values == "Positive").sum())),
            negative=("sentiment", lambda values: int((values == "Negative").sum())),
            avg_rating=("rating", "mean"),
        )
        .reset_index()
        .rename(columns={"themes": "theme"})
        .sort_values(["reviews", "theme"], ascending=[False, True])
    )
    summary["positive_share"] = (summary["positive"] / summary["reviews"] * 100).round(1)
    summary["negative_share"] = (summary["negative"] / summary["reviews"] * 100).round(1)
    return summary


def build_insights(analysed: pd.DataFrame) -> list[dict[str, Any]]:
    """Build evidence-linked findings from measured review data."""
    total = len(analysed)
    summary = theme_summary(analysed)
    insights: list[dict[str, Any]] = []
    if total == 0:
        return insights

    rated = analysed["rating"].dropna()
    positive_pct = round((analysed["sentiment"] == "Positive").mean() * 100, 1)
    top_theme = summary[summary["theme"] != "General feedback"].head(1)
    if not top_theme.empty:
        row = top_theme.iloc[0]
        evidence = analysed[analysed["themes"].apply(lambda tags: row["theme"] in tags)].head(3)
        insights.append({
            "id": "most-mentioned-theme",
            "title": f"{row['theme']} is the most discussed theme",
            "finding": f"{int(row['reviews'])} of {total} reviews mention {str(row['theme']).lower()} ({row['reviews'] / total * 100:.1f}%). This measures discussion frequency, not customer preference by itself.",
            "theme": str(row["theme"]),
            "evidence_count": int(row["reviews"]),
            "evidence": evidence["review"].tolist(),
            "status": "Needs human review",
        })

    delivery = summary[summary["theme"] == "Delivery experience"]
    if not delivery.empty:
        delivery_reviews = analysed[analysed["themes"].apply(lambda tags: "Delivery experience" in tags)]
        high_rated_delivery = delivery_reviews[delivery_reviews["rating"].ge(4)]
        low_rated_delivery = delivery_reviews[delivery_reviews["rating"].le(2)]
        if len(high_rated_delivery) and len(low_rated_delivery):
            evidence = pd.concat([high_rated_delivery.head(2), low_rated_delivery.head(2)])
            insights.append({
                "id": "delivery-mixed-experience",
                "title": "Delivery feedback is mixed, even when ratings are high",
                "finding": f"Among {len(delivery_reviews)} reviews that mention delivery, {len(high_rated_delivery)} have ratings of 4–5 and {len(low_rated_delivery)} have ratings of 1–2. Read the examples before deciding what this means for operations.",
                "theme": "Delivery experience",
                "evidence_count": int(len(delivery_reviews)),
                "evidence": evidence["review"].tolist(),
                "status": "Needs human review",
            })
        elif len(high_rated_delivery) >= 2:
            insights.append({
                "id": "delivery-high-rated-mentions",
                "title": "Some customers mention delivery in high-rated reviews",
                "finding": f"{len(high_rated_delivery)} of {len(delivery_reviews)} delivery-related reviews carry a 4–5 rating. The text should be checked to distinguish praise from complaints about delivery.",
                "theme": "Delivery experience",
                "evidence_count": int(len(high_rated_delivery)),
                "evidence": high_rated_delivery["review"].head(3).tolist(),
                "status": "Needs human review",
            })

    if len(rated):
        insights.append({
            "id": "rating-overview",
            "title": "Overall rating snapshot",
            "finding": f"The mean rating is {rated.mean():.2f}/5 across {len(rated)} reviews with valid ratings. {positive_pct:.1f}% of all reviews are classified positive using ratings where available.",
            "theme": "Overall",
            "evidence_count": int(len(rated)),
            "evidence": analysed[analysed["rating"].notna()]["review"].head(3).tolist(),
            "status": "Needs human review",
        })

    # Give the reviewer something concrete even for a very small dataset.
    if not insights:
        insights.append({
            "id": "small-sample",
            "title": "Small sample: inspect individual reviews first",
            "finding": f"Only {total} reviews are available. Treat patterns as early signals, not stable customer preferences.",
            "theme": "Overall",
            "evidence_count": total,
            "evidence": analysed["review"].head(3).tolist(),
            "status": "Needs human review",
        })
    return insights


def sentiment_counts(analysed: pd.DataFrame) -> dict[str, int]:
    counts = Counter(analysed["sentiment"].tolist())
    return {key: int(counts.get(key, 0)) for key in ("Positive", "Neutral", "Negative")}
