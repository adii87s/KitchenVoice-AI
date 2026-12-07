import pandas as pd
import pytest

from src.analysis import (
    analyze_reviews, best_product, build_insights, clean_reviews,
    classify_issues, classify_sentiment, classify_themes,
    improvement_recommendations, product_issue_summary, product_strength_summary, product_summary,
    theme_summary,
)
from src.landing_page import generate_landing_page


def test_clean_reviews_normalizes_columns_and_deduplicates():
    raw = pd.DataFrame({"Review Text": ["Fresh and tasty food", "Fresh and tasty food", "Too late"], "Stars": [5, 5, 2]})
    cleaned = clean_reviews(raw)
    assert len(cleaned) == 2
    assert cleaned.attrs["duplicates_removed"] == 1
    assert list(cleaned.columns)[:3] == ["review", "rating", "date"]


def test_clean_reviews_requires_review_text():
    with pytest.raises(ValueError, match="Could not find"):
        clean_reviews(pd.DataFrame({"stars": [5]}))


def test_sentiment_uses_rating_first():
    assert classify_sentiment("Amazing food", 1) == "Negative"
    assert classify_sentiment("It was okay", 5) == "Positive"
    assert classify_sentiment("Just average", None) == "Neutral"


def test_theme_classification_can_assign_multiple_themes():
    labels = classify_themes("The tasty food arrived late and the packaging leaked")
    assert "Taste & food quality" in labels
    assert "Delivery experience" in labels
    assert "Packaging" in labels


def test_summary_counts_unique_reviews_and_insights_have_evidence():
    raw = pd.DataFrame({
        "review": ["Delicious fresh food", "Late delivery but tasty", "Packaging leaked"],
        "rating": [5, 4, 2],
    })
    analysed = analyze_reviews(clean_reviews(raw))
    summary = theme_summary(analysed)
    taste = summary[summary.theme == "Taste & food quality"].iloc[0]
    assert taste.reviews == 2
    insights = build_insights(analysed)
    assert insights
    assert all("evidence" in insight for insight in insights)


def test_landing_page_uses_review_excerpts_and_does_not_make_award_claims():
    raw = pd.DataFrame({"review": ["Loved the fresh food", "Great packaging"], "rating": [5, 5]})
    analysed = analyze_reviews(clean_reviews(raw))
    html = generate_landing_page(analysed, "Demo Kitchen")
    assert "Demo Kitchen" in html
    assert "Loved the fresh food" in html
    assert "award-winning" not in html.lower()


def test_reviews_without_ratings_are_supported():
    cleaned = clean_reviews(pd.DataFrame({"text": ["Delicious and fresh", "Delivery was late"]}))
    analysed = analyze_reviews(cleaned)
    assert analysed["rating"].isna().all()
    assert set(analysed["sentiment"]).issubset({"Positive", "Neutral", "Negative"})


def test_specific_salt_issues_are_separated_and_positive_mentions_not_flagged():
    assert classify_issues("The biryani was too salty.") == ["Too salty"]
    assert classify_issues("The curry needs more salt.") == ["Needs more salt"]
    assert classify_issues("The salt level was perfect and it was not too salty.") == []


def test_product_ranking_and_recommendation_are_dish_specific():
    raw = pd.DataFrame({
        "review": [
            "Fresh and delicious flavour", "Really tasty and fresh", "Loved the food",
            "The curry was too salty", "This dish was too salty", "Too salty for my taste",
        ],
        "rating": [5, 5, 5, 2, 2, 1],
        "item": ["Paneer bowl", "Paneer bowl", "Paneer bowl", "Dal fry", "Dal fry", "Dal fry"],
    })
    analysed = analyze_reviews(clean_reviews(raw))
    performance = product_summary(analysed)
    assert performance.iloc[0]["product"] == "Paneer bowl"
    assert performance[performance["product"] == "Dal fry"].iloc[0]["status"] == "Needs attention"
    assert best_product(analysed)["product"] == "Paneer bowl"

    dish_issues = product_issue_summary(analysed, "Dal fry")
    assert len(dish_issues) == 1
    assert dish_issues.iloc[0]["issue"] == "Too salty"
    assert int(dish_issues.iloc[0]["reviews"]) == 3

    recommendations = improvement_recommendations(analysed)
    assert recommendations[0]["product"] == "Dal fry"
    assert recommendations[0]["issue"] == "Too salty"

def test_positive_strengths_are_explicit_and_dish_specific():
    raw = pd.DataFrame({
        "review": [
            "Delicious and fresh food, loved the homemade taste.",
            "The salt level was perfect and the spice level was perfect.",
            "The dal fry was too salty.",
        ],
        "rating": [5, 5, 2],
        "item": ["Paneer bowl", "Paneer bowl", "Dal fry"],
    })
    analysed = analyze_reviews(clean_reviews(raw))
    strengths = product_strength_summary(analysed)
    paneer_aspects = set(strengths[strengths["product"] == "Paneer bowl"]["aspect"])
    assert "Food taste & freshness" in paneer_aspects
    assert "Seasoning balance" in paneer_aspects
    assert strengths[strengths["product"] == "Dal fry"].empty

