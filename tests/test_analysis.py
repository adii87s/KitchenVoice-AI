import pandas as pd
import pytest

from src.analysis import analyze_reviews, build_insights, clean_reviews, classify_sentiment, classify_themes, theme_summary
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
