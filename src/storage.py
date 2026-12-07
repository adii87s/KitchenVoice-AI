"""Small SQLite store for human decisions and review-level corrections."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "kitchenvoice.db"


def _connect(db_path: str | Path = DEFAULT_DB) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_db(db_path: str | Path = DEFAULT_DB) -> None:
    with _connect(db_path) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS insight_decisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                insight_id TEXT NOT NULL,
                decision TEXT NOT NULL,
                rationale TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(insight_id)
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS review_corrections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                review_id TEXT NOT NULL UNIQUE,
                corrected_themes TEXT NOT NULL,
                rationale TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )


def save_insight_decision(insight_id: str, decision: str, rationale: str, db_path: str | Path = DEFAULT_DB) -> None:
    with _connect(db_path) as connection:
        connection.execute(
            """INSERT INTO insight_decisions (insight_id, decision, rationale)
               VALUES (?, ?, ?)
               ON CONFLICT(insight_id) DO UPDATE SET
                 decision=excluded.decision,
                 rationale=excluded.rationale,
                 updated_at=CURRENT_TIMESTAMP""",
            (insight_id, decision, rationale.strip()),
        )


def save_review_correction(review_id: str, corrected_themes: list[str], rationale: str, db_path: str | Path = DEFAULT_DB) -> None:
    with _connect(db_path) as connection:
        connection.execute(
            """INSERT INTO review_corrections (review_id, corrected_themes, rationale)
               VALUES (?, ?, ?)
               ON CONFLICT(review_id) DO UPDATE SET
                 corrected_themes=excluded.corrected_themes,
                 rationale=excluded.rationale,
                 updated_at=CURRENT_TIMESTAMP""",
            (review_id, ", ".join(corrected_themes), rationale.strip()),
        )


def get_decisions(db_path: str | Path = DEFAULT_DB) -> list[dict[str, Any]]:
    initialize_db(db_path)
    with _connect(db_path) as connection:
        rows = connection.execute("SELECT * FROM insight_decisions ORDER BY updated_at DESC").fetchall()
    return [dict(row) for row in rows]


def get_corrections(db_path: str | Path = DEFAULT_DB) -> list[dict[str, Any]]:
    initialize_db(db_path)
    with _connect(db_path) as connection:
        rows = connection.execute("SELECT * FROM review_corrections ORDER BY updated_at DESC").fetchall()
    return [dict(row) for row in rows]


def export_decisions_markdown(db_path: str | Path = DEFAULT_DB) -> str:
    decisions = get_decisions(db_path)
    corrections = get_corrections(db_path)
    lines = ["# Human review log", "", "This file is generated from the local KitchenVoice SQLite decision store.", ""]
    lines += ["## Insight decisions", ""]
    if not decisions:
        lines.append("No insight decisions recorded yet.")
    for row in decisions:
        lines += [
            f"### {row['insight_id']}",
            f"- Decision: **{row['decision']}**",
            f"- Updated: {row['updated_at']}",
            f"- Rationale: {row['rationale'] or 'Not provided'}",
            "",
        ]
    lines += ["## Review-level corrections", ""]
    if not corrections:
        lines.append("No review-level corrections recorded yet.")
    for row in corrections:
        lines += [
            f"### {row['review_id']}",
            f"- Corrected themes: {row['corrected_themes']}",
            f"- Updated: {row['updated_at']}",
            f"- Rationale: {row['rationale'] or 'Not provided'}",
            "",
        ]
    return "\n".join(lines).strip() + "\n"
