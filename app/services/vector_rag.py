import logging
import math
import re
import sqlite3
from collections import Counter
from pathlib import Path

from app.config import settings

logger = logging.getLogger(__name__)

SEED_INCIDENTS: list[dict[str, str]] = [
    {
        "id": "past-inc-2026-03-12",
        "error_signature": "Redis connection timeout cache eviction OOM memory pressure",
        "resolution": (
            "March 12 Outage: payment-api Redis cache saturation caused 503 errors. "
            "Solved by clearing Redis cache and scaling cache cluster from 2 to 4 nodes."
        ),
    },
    {
        "id": "past-inc-2026-01-05",
        "error_signature": "database connection pool exhausted HikariCP timeout thread limit",
        "resolution": (
            "Jan 05 Outage: payment-api connection pool exhaustion after aggressive pool "
            "downsizing. Solved by expanding DB pool max_connections from 10 back to 50 "
            "and reverting timeout from 2s to 30s."
        ),
    },
]

STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "after",
    "this",
    "that",
    "into",
    "while",
    "error",
    "warn",
    "critical",
}


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z0-9_]+", text.lower())
    return [token for token in tokens if len(token) > 2 and token not in STOPWORDS]


def _cosine_similarity(left: Counter[str], right: Counter[str]) -> float:
    if not left or not right:
        return 0.0

    shared = set(left) & set(right)
    numerator = sum(left[token] * right[token] for token in shared)
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)


class IncidentRAGService:
    """Local RAG store using SQLite plus deterministic bag-of-words vectors."""

    def __init__(self) -> None:
        self._db_path = Path(settings.rag_sqlite_db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._seed_if_empty()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS incident_resolutions (
                    incident_id TEXT PRIMARY KEY,
                    error_signature TEXT NOT NULL,
                    resolution_summary TEXT NOT NULL,
                    searchable_text TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _seed_if_empty(self) -> None:
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM incident_resolutions").fetchone()[0]
            if count > 0:
                return

            conn.executemany(
                """
                INSERT INTO incident_resolutions (
                    incident_id, error_signature, resolution_summary, searchable_text
                ) VALUES (?, ?, ?, ?)
                """,
                [
                    (
                        item["id"],
                        item["error_signature"],
                        item["resolution"],
                        f"{item['error_signature']} {item['resolution']}",
                    )
                    for item in SEED_INCIDENTS
                ],
            )
            conn.commit()
            logger.info("Seeded %d past incidents into SQLite RAG store", len(SEED_INCIDENTS))

    def search_past_incidents(self, current_error_message: str) -> str:
        if not current_error_message or not current_error_message.strip():
            return "No historical incident context available."

        query_vector = Counter(_tokenize(current_error_message))
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT incident_id, error_signature, resolution_summary, searchable_text
                    FROM incident_resolutions
                    """
                ).fetchall()
        except sqlite3.Error as exc:
            logger.warning("SQLite RAG query failed: %s", exc)
            return "Historical incident context could not be loaded."

        scored: list[tuple[float, sqlite3.Row]] = []
        for row in rows:
            row_vector = Counter(_tokenize(row["searchable_text"]))
            score = _cosine_similarity(query_vector, row_vector)
            scored.append((score, row))

        matches = [
            row
            for score, row in sorted(scored, key=lambda item: item[0], reverse=True)
            if score > 0
        ][:2]

        if not matches:
            return "No closely matching historical incidents found in the knowledge base."

        lines = [
            f"  {index + 1}. {row['resolution_summary']}"
            for index, row in enumerate(matches)
        ]
        return "Relevant past incident resolutions:\n" + "\n".join(lines)

    def store_resolution(
        self,
        incident_id: str,
        error_signature: str,
        resolution_summary: str,
    ) -> None:
        if not incident_id or not resolution_summary:
            logger.warning("Skipping RAG store write because incident_id or summary is empty")
            return

        searchable_text = f"{error_signature} {resolution_summary}"
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO incident_resolutions (
                        incident_id, error_signature, resolution_summary, searchable_text
                    ) VALUES (?, ?, ?, ?)
                    """,
                    (
                        incident_id,
                        error_signature or incident_id,
                        resolution_summary,
                        searchable_text,
                    ),
                )
                conn.commit()
            logger.info("Stored resolution for incident %s in RAG index", incident_id)
        except sqlite3.Error as exc:
            logger.warning("Failed to store resolution in RAG index: %s", exc)
