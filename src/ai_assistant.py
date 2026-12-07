"""Optional OpenAI-powered interpretation and grounded chat over review data."""

from __future__ import annotations

import json
import os
import re
from typing import Any

import pandas as pd

from src.analysis import issue_summary, product_summary


def _client(api_key: str | None = None):
    key = api_key or os.getenv("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("Add an OpenAI API key in the app sidebar or set OPENAI_API_KEY.")
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("The OpenAI package is missing. Run pip install -r requirements.txt.") from exc
    return OpenAI(api_key=key)


def _safe_records(frame: pd.DataFrame, columns: list[str], limit: int = 20) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for _, row in frame.head(limit).iterrows():
        item: dict[str, Any] = {}
        for column in columns:
            value = row.get(column)
            if value is None or pd.isna(value):
                item[column] = None
            elif isinstance(value, (int, float)):
                item[column] = float(value) if column == "avg_rating" else int(value) if float(value).is_integer() else float(value)
            else:
                item[column] = str(value)
        records.append(item)
    return records


def _review_context(analysed: pd.DataFrame, question: str | None = None) -> dict[str, Any]:
    if analysed.empty:
        raise ValueError("There are no reviews loaded. Upload a review file first.")

    rated = analysed["rating"].dropna()
    product_frame = product_summary(analysed)
    issue_frame = issue_summary(analysed)
    total = len(analysed)

    if question:
        terms = [term for term in re.findall(r"[a-zA-Z]{4,}", question.lower()) if term not in {"what", "which", "that", "this", "with", "from", "have", "does", "should", "could", "would", "dish", "food", "review", "reviews"}]
        if terms:
            mask = analysed["review"].str.lower().apply(lambda text: any(term in text for term in terms))
            relevant = analysed[mask]
        else:
            relevant = analysed.iloc[0:0]
    else:
        relevant = analysed.iloc[0:0]
    if relevant.empty:
        relevant = analysed
    sample = []
    for _, row in relevant.head(35).iterrows():
        rating = row.get("rating")
        sample.append({
            "review": str(row["review"]),
            "rating": None if pd.isna(rating) else float(rating),
            "dish": str(row.get("item", "Not specified")),
            "sentiment": str(row.get("sentiment", "Unknown")),
            "issues": list(row.get("issues", [])),
        })

    return {
        "dataset": {
            "review_count": total,
            "rated_review_count": int(len(rated)),
            "average_rating": round(float(rated.mean()), 2) if len(rated) else None,
            "positive_review_share_percent": round(float((analysed["sentiment"] == "Positive").mean() * 100), 1),
        },
        "dish_performance": _safe_records(product_frame, ["product", "reviews", "rated_reviews", "avg_rating", "positive_share", "negative_share", "status"], 20),
        "recurring_issues": _safe_records(issue_frame, ["issue", "reviews", "products"], 20),
        "relevant_review_examples": sample,
        "scope_note": "All metrics above were calculated locally from the uploaded dataset. Reviews are a bounded sample, not the entire source file.",
    }


def generate_ai_observations(
    analysed: pd.DataFrame,
    insights: list[dict[str, Any]],
    api_key: str | None = None,
    model: str | None = None,
) -> tuple[str, list[str]]:
    """Return a cautious qualitative summary; never delegate numeric calculations to the LLM."""
    context = _review_context(analysed)
    prompt = {
        "task": "Identify up to three useful qualitative observations for a cloud kitchen owner.",
        "rules": [
            "Use only the supplied dataset context and evidence-linked findings.",
            "Do not invent percentages, counts, menu items, customer identities, or promises.",
            "Separate observation from interpretation and say when evidence is weak.",
            "Do not call a theme a customer preference solely because it is frequently mentioned.",
            "For dish-level issues, name the affected dish and never generalise to the whole kitchen without evidence.",
            "Return valid JSON with keys observations (array of strings) and caveats (array of strings).",
        ],
        "dataset_context": context,
        "evidence_linked_findings": insights[:12],
    }
    response = _client(api_key).chat.completions.create(
        model=model or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0.2,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": "You are a careful customer-research analyst. You do not overclaim or invent evidence."},
            {"role": "user", "content": json.dumps(prompt, ensure_ascii=False, default=str)},
        ],
    )
    payload = json.loads(response.choices[0].message.content or "{}")
    observations = [str(value) for value in payload.get("observations", [])][:3]
    caveats = [str(value) for value in payload.get("caveats", [])][:5]
    if not observations:
        raise RuntimeError("The AI response did not contain any usable observations.")
    return "\n\n".join(f"{index + 1}. {value}" for index, value in enumerate(observations)), caveats


def answer_review_question(
    question: str,
    analysed: pd.DataFrame,
    chat_history: list[dict[str, str]] | None = None,
    api_key: str | None = None,
    model: str | None = None,
) -> str:
    """Answer a user's natural-language question using only this review dataset."""
    if not question.strip():
        raise ValueError("Enter a question about the uploaded reviews.")
    context = _review_context(analysed, question)
    system = (
        "You are KitchenVoice AI, a careful restaurant feedback analyst. Answer using only the supplied "
        "uploaded-review context. If the dataset does not support an answer, say so plainly and suggest "
        "what data is missing. Distinguish measured facts from interpretations. When discussing a dish, "
        "name that dish. Never invent a review, percentage, product, ingredient, or customer story. "
        "Do not claim causation from correlation. Give practical, small experiments the kitchen can test. "
        "Use concise, friendly language. The numeric summaries are computed by Python and must not be altered."
    )
    messages: list[dict[str, str]] = [
        {"role": "system", "content": system},
        {"role": "system", "content": "Uploaded dataset context:\n" + json.dumps(context, ensure_ascii=False, default=str)},
    ]
    for message in (chat_history or [])[-8:]:
        if message.get("role") in {"user", "assistant"} and message.get("content"):
            messages.append({"role": message["role"], "content": message["content"][:2500]})
    messages.append({"role": "user", "content": question[:1500]})

    response = _client(api_key).chat.completions.create(
        model=model or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0.25,
        max_tokens=800,
        messages=messages,
    )
    answer = (response.choices[0].message.content or "").strip()
    if not answer:
        raise RuntimeError("The AI returned an empty answer. Please try asking in a different way.")
    return answer
