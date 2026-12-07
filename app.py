from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

from src.ai_assistant import generate_ai_observations
from src.analysis import analyze_reviews, build_insights, clean_reviews, sentiment_counts, theme_summary
from src.landing_page import generate_landing_page
from src.storage import (
    export_decisions_markdown,
    get_corrections,
    get_decisions,
    initialize_db,
    save_insight_decision,
    save_review_correction,
)

ROOT = Path(__file__).resolve().parent
SAMPLE_PATH = ROOT / "data" / "sample_reviews.csv"

st.set_page_config(page_title="KitchenVoice AI", page_icon="🍲", layout="wide")

st.markdown(
    """<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
    html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
    .block-container { padding-top: 2rem; max-width: 1400px; }
    h1,h2,h3 { font-family: 'Manrope', sans-serif; letter-spacing: -0.035em; }
    [data-testid="stMetric"] { background: #f4f7f1; padding: 16px; border-radius: 14px; border: 1px solid #e5ebdf; }
    .hero-kicker { color:#3f7659; font-size:.78rem; font-weight:800; letter-spacing:.15em; }
    .muted { color:#66746d; }
    </style>""",
    unsafe_allow_html=True,
)

initialize_db()


def load_sample() -> pd.DataFrame:
    return pd.read_csv(SAMPLE_PATH)


def set_data(raw: pd.DataFrame, label: str) -> None:
    cleaned = clean_reviews(raw)
    analysed_frame = analyze_reviews(cleaned)
    # Re-apply saved human corrections when the same review text is uploaded again.
    saved_corrections = {row["review_id"]: row["corrected_themes"] for row in get_corrections()}
    for row_index, row in analysed_frame.iterrows():
        corrected = saved_corrections.get(row["review_id"])
        if corrected:
            tags = [tag.strip() for tag in corrected.split(",") if tag.strip()]
            analysed_frame.at[row_index, "themes"] = tags
            analysed_frame.at[row_index, "theme_labels"] = ", ".join(tags)
    st.session_state["analysed"] = analysed_frame
    st.session_state["data_label"] = label
    st.session_state["duplicates_removed"] = cleaned.attrs.get("duplicates_removed", 0)
    st.session_state.pop("ai_observations", None)
    st.session_state.pop("ai_caveats", None)


if "analysed" not in st.session_state:
    set_data(load_sample(), "Synthetic demo dataset")

with st.sidebar:
    st.markdown("## 🍲 KitchenVoice AI")
    st.caption("Turn customer reviews into better decisions and clearer trust signals.")
    st.divider()
    uploaded = st.file_uploader("Upload reviews (CSV or Excel)", type=["csv", "xlsx"])
    if uploaded is not None:
        try:
            raw_uploaded = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
            set_data(raw_uploaded, f"Uploaded: {uploaded.name}")
            st.success("Reviews loaded and analysed.")
        except Exception as exc:
            st.error(str(exc))
    if st.button("Load sample dataset", use_container_width=True):
        set_data(load_sample(), "Synthetic demo dataset")
    st.divider()
    st.caption("Analysis mode")
    st.write("**Transparent local analysis** is always available.")
    st.write("**Optional AI narrative:** " + ("API key detected" if os.getenv("OPENAI_API_KEY") else "API key not configured"))
    st.caption("Demo reviews are fictional examples, not real Zomato customer feedback.")

analysed = st.session_state["analysed"]
insights = build_insights(analysed)
summary = theme_summary(analysed)
counts = sentiment_counts(analysed)

st.markdown('<div class="hero-kicker">CUSTOMER RESEARCH FOR INDEPENDENT FOOD BUSINESSES</div>', unsafe_allow_html=True)
st.title("KitchenVoice AI")
st.markdown("Understand what customers value. Spot what needs work. Turn evidence into a more trustworthy first impression.")
meta_col, duplicate_col = st.columns([3, 1])
with meta_col:
    st.caption(f"Dataset: **{st.session_state['data_label']}** · {len(analysed)} unique reviews")
with duplicate_col:
    st.caption(f"Exact duplicates removed: {st.session_state.get('duplicates_removed', 0)}")

overview_tab, insights_tab, reviews_tab, decisions_tab, trust_tab = st.tabs(
    ["Overview", "AI & insights", "Review explorer", "Human decisions", "Trust page"]
)

with overview_tab:
    rated = analysed["rating"].dropna()
    positive_pct = (counts["Positive"] / len(analysed) * 100) if len(analysed) else 0
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Reviews analysed", f"{len(analysed):,}")
    k2.metric("Average rating", f"{rated.mean():.2f}/5" if len(rated) else "Not available")
    k3.metric("Positive reviews", f"{positive_pct:.1f}%")
    k4.metric("Themes detected", f"{len(summary[summary.theme != 'General feedback'])}")

    left, right = st.columns([1, 1.35])
    with left:
        st.subheader("Sentiment snapshot")
        sentiment_df = pd.DataFrame({"Sentiment": list(counts.keys()), "Reviews": list(counts.values())})
        fig = px.pie(sentiment_df, names="Sentiment", values="Reviews", hole=0.62)
        fig.update_layout(margin=dict(l=5, r=5, t=10, b=10), legend_title="", height=300)
        st.plotly_chart(fig, use_container_width=True)
    with right:
        st.subheader("What customers mention")
        chart_data = summary[summary.theme != "General feedback"].sort_values("reviews", ascending=True)
        if not chart_data.empty:
            fig = px.bar(chart_data, x="reviews", y="theme", orientation="h", text="reviews",
                         labels={"reviews": "Unique reviews", "theme": "Theme"})
            fig.update_traces(textposition="outside")
            fig.update_layout(margin=dict(l=5, r=30, t=10, b=10), height=300, showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No recurring themes were identified in this sample.")

    st.subheader("Theme detail")
    display_summary = summary.copy()
    if "avg_rating" in display_summary:
        display_summary["avg_rating"] = display_summary["avg_rating"].round(2)
    st.dataframe(display_summary, use_container_width=True, hide_index=True)
    st.caption("Reviews can mention multiple themes, so theme counts may add up to more than the total number of reviews.")

with insights_tab:
    st.subheader("Evidence-first findings")
    st.write("Counts and rating statistics are calculated by Python. Optional AI text is qualitative and must be checked by a person.")
    for item in insights:
        with st.container(border=True):
            st.markdown(f"**{item['title']}**")
            st.write(item["finding"])
            st.caption(f"Evidence set: {item['evidence_count']} review(s) · Theme: {item['theme']}")
            with st.expander("Inspect supporting reviews"):
                for quote in item["evidence"]:
                    st.markdown(f"> {quote}")

    st.divider()
    st.subheader("Ask AI to interpret the evidence")
    st.caption("Requires OPENAI_API_KEY. The AI receives a bounded sample and measured findings; it does not calculate dashboard metrics.")
    if st.button("Generate AI observations", type="primary", disabled=not bool(os.getenv("OPENAI_API_KEY"))):
        with st.spinner("Reviewing evidence..."):
            try:
                observation_text, caveats = generate_ai_observations(analysed, insights)
                st.session_state["ai_observations"] = observation_text
                st.session_state["ai_caveats"] = caveats
            except Exception as exc:
                st.error(str(exc))
    if st.session_state.get("ai_observations"):
        st.markdown(st.session_state["ai_observations"])
        if st.session_state.get("ai_caveats"):
            st.markdown("**AI caveats**")
            for caveat in st.session_state["ai_caveats"]:
                st.markdown(f"- {caveat}")

with reviews_tab:
    st.subheader("Search and inspect individual reviews")
    search = st.text_input("Search review text", placeholder="Try: packaging, spicy, delivery...")
    sentiment_filter = st.multiselect("Sentiment", ["Positive", "Neutral", "Negative"], default=["Positive", "Neutral", "Negative"])
    theme_options = sorted({theme for tags in analysed["themes"] for theme in tags})
    theme_filter = st.multiselect("Theme", theme_options)
    filtered = analysed[analysed["sentiment"].isin(sentiment_filter)].copy()
    if search:
        filtered = filtered[filtered["review"].str.contains(search, case=False, na=False)]
    if theme_filter:
        filtered = filtered[filtered["themes"].apply(lambda tags: any(theme in tags for theme in theme_filter))]
    st.caption(f"Showing {len(filtered)} of {len(analysed)} reviews")
    st.dataframe(filtered[["review_id", "review", "rating", "sentiment", "theme_labels", "source", "item"]],
                 use_container_width=True, hide_index=True)
    st.download_button("Download analysed reviews (CSV)", filtered.drop(columns=["themes"]).to_csv(index=False).encode("utf-8"),
                       "kitchenvoice_analysed_reviews.csv", "text/csv")

with decisions_tab:
    st.subheader("Human review: accept, reject, or revise")
    st.write("This is where your judgement matters. Record why a finding is useful or why the AI/rule-based analysis is wrong.")
    existing = {row["insight_id"]: row for row in get_decisions()}
    decision_options = ["Accept", "Reject", "Needs more evidence"]
    for item in insights:
        current = existing.get(item["id"], {})
        with st.container(border=True):
            st.markdown(f"**{item['title']}**")
            st.write(item["finding"])
            with st.form(f"decision_{item['id']}"):
                selected = st.selectbox("Your decision", decision_options,
                                        index=decision_options.index(current["decision"]) if current.get("decision") in decision_options else 2,
                                        key=f"select_{item['id']}")
                rationale = st.text_area("Why? What did the analysis miss?", value=current.get("rationale", ""),
                                         key=f"rationale_{item['id']}", placeholder="Explain your judgement with reference to the reviews...")
                submitted = st.form_submit_button("Save decision")
                if submitted:
                    save_insight_decision(item["id"], selected, rationale)
                    st.success("Decision saved locally.")

    st.divider()
    st.subheader("Correct a review's theme labels")
    review_choices = {f"{row.review_id} · {row.review[:75]}": row for row in analysed.itertuples()}
    chosen_label = st.selectbox("Choose a review", list(review_choices.keys()))
    chosen_review = review_choices[chosen_label]
    st.info(chosen_review.review)
    current_tags = chosen_review.themes
    corrected_tags = st.multiselect("Correct themes", theme_options, default=current_tags)
    correction_note = st.text_input("Reason for correction", placeholder="e.g. 'cold' refers to food temperature, not delivery speed")
    if st.button("Save review correction"):
        save_review_correction(chosen_review.review_id, corrected_tags, correction_note)
        row_index = int(chosen_review.Index)
        st.session_state["analysed"].at[row_index, "themes"] = corrected_tags
        st.session_state["analysed"].at[row_index, "theme_labels"] = ", ".join(corrected_tags)
        st.success("Correction saved and applied to the current analysis.")
        st.rerun()

    st.divider()
    decisions_md = export_decisions_markdown()
    st.download_button("Download human review log (Markdown)", decisions_md, "decisions.md", "text/markdown")
    saved_decisions = get_decisions()
    saved_corrections = get_corrections()
    st.caption(f"Saved locally: {len(saved_decisions)} insight decisions · {len(saved_corrections)} review corrections")

with trust_tab:
    st.subheader("Create a one-page customer trust page")
    st.write("This page uses the uploaded review set. It avoids fabricated awards, superlatives, and operational promises.")
    kitchen_name = st.text_input("Kitchen name", value="Your Kitchen")
    short_intro = st.text_area("Short introduction", value="Thoughtful food, made with care and improved by listening to our customers.")
    order_url = st.text_input("Ordering link (optional)", placeholder="https://...")
    all_themes = [theme for theme in summary["theme"].tolist() if theme != "General feedback"]
    defaults = all_themes[:3]
    approved = st.multiselect("Customer themes to feature", all_themes, default=defaults)
    if st.button("Generate customer page", type="primary"):
        try:
            page_html = generate_landing_page(analysed, kitchen_name, short_intro, order_url, approved)
            st.session_state["generated_page"] = page_html
            outputs = ROOT / "outputs"
            outputs.mkdir(exist_ok=True)
            (outputs / "customer_trust_page.html").write_text(page_html, encoding="utf-8")
        except Exception as exc:
            st.error(str(exc))
    if st.session_state.get("generated_page"):
        components.html(st.session_state["generated_page"], height=950, scrolling=True)
        st.download_button("Download customer trust page (HTML)", st.session_state["generated_page"],
                           "customer_trust_page.html", "text/html")
        st.warning("Before publishing: confirm every statement, obtain permission for testimonial use, and replace the demo kitchen details.")

st.divider()
st.caption("KitchenVoice AI · Evidence-first prototype · Synthetic demo reviews are clearly labelled. Review all outputs before using them with customers.")
