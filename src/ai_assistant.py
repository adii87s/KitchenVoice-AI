"""Optional LLM narrative layer. Numeric facts remain Python-computed."""

from __future__ import annotations

import json
import os
from typing import Any

import pandas as pd


def generate_ai_observations(analysed: pd.DataFrame, insights: list[dict[str, Any]]) -> tuple[str, list[str]]:
    """Return a cautious qualitative summary and caveats.

    Requires OPENAI_API_KEY and the optional openai package. The model receives
    a bounded set of review excerpts and measured findings; it is instructed not
    to invent numbers, dishes, customer identities, or claims.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set. Add it to your environment to enable AI-assisted observations.")

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("The optional 'openai' package is not installed. Run pip install -r requirements.txt.") from exc

    sample = analysed[["review", "rating", "sentiment", "theme_labels"]].head(60).to_dict(orient="records")
    measured = [
        {"title": item["title"], "finding": item["finding"], "evidence_count": item["evidence_count"]}
        for item in insights
    ]
    prompt = {
        "task": "Identify up to three useful qualitative observations for a cloud kitchen owner.",
        "rules": [
            "Use only the supplied review excerpts and measured findings.",
            "Do not invent percentages, counts, menu items, customer identities, or promises.",
            "Separate observation from interpretation and say when evidence is weak.",
            "Do not call a theme a customer preference solely because it is frequently mentioned.",
            "Return valid JSON with keys observations (array of strings) and caveats (array of strings).",
        ],
        "measured_findings": measured,
        "review_sample": sample,
    }
    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0.2,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": "You are a careful customer-research analyst. Do not overclaim."},
            {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
        ],
    )
    payload = json.loads(response.choices[0].message.content or "{}")
    observations = [str(value) for value in payload.get("observations", [])][:3]
    caveats = [str(value) for value in payload.get("caveats", [])][:5]
    if not observations:
        raise RuntimeError("The AI response did not contain any usable observations.")
    return "\n\n".join(f"{index + 1}. {value}" for index, value in enumerate(observations)), caveats
