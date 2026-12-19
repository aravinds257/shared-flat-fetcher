"""SQLite persistence and CSV/JSON export for evaluated listings."""

from __future__ import annotations

import csv
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Tuple

from tracker.models import EvaluatedListing


class ListingStore:
    """Persists listings in SQLite and exports to CSV and JSON."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS listings (
                    source TEXT NOT NULL,
                    external_id TEXT NOT NULL,
                    url TEXT NOT NULL,
                    title TEXT NOT NULL,
                    area TEXT NOT NULL,
                    monthly_rent INTEGER NOT NULL,
                    effective_monthly_cost INTEGER NOT NULL,
                    passes_hard_filters INTEGER NOT NULL,
                    overall_score INTEGER NOT NULL,
                    alerted INTEGER NOT NULL DEFAULT 0,
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    PRIMARY KEY (source, external_id)
                )
                """
            )

    def upsert(self, item: EvaluatedListing) -> Tuple[bool, bool]:
        """Insert or update a listing.

        Returns (is_new, is_price_drop).
        """
        now = datetime.now(timezone.utc).isoformat()
        payload = item.model_dump_json()
        raw = item.listing

        with self._connect() as conn:
            row = conn.execute(
                "SELECT monthly_rent FROM listings WHERE source = ? AND external_id = ?",
                (raw.source, raw.external_id),
            ).fetchone()

            if row is None:
                conn.execute(
                    """
                    INSERT INTO listings (
                        source, external_id, url, title, area,
                        monthly_rent, effective_monthly_cost,
                        passes_hard_filters, overall_score, alerted,
                        first_seen_at, last_seen_at, payload_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
                    """,
                    (
                        raw.source,
                        raw.external_id,
                        raw.url,
                        raw.title,
                        raw.area,
                        raw.monthly_rent,
                        item.effective_monthly_cost,
                        1 if item.passes_hard_filters else 0,
                        item.overall_score,
                        now,
                        now,
                        payload,
                    ),
                )
                return (True, False)

            prev_rent = int(row[0])
            is_price_drop = raw.monthly_rent < prev_rent
            conn.execute(
                """
                UPDATE listings SET
                    url = ?, title = ?, area = ?,
                    monthly_rent = ?, effective_monthly_cost = ?,
                    passes_hard_filters = ?, overall_score = ?,
                    last_seen_at = ?, payload_json = ?
                WHERE source = ? AND external_id = ?
                """,
                (
                    raw.url,
                    raw.title,
                    raw.area,
                    raw.monthly_rent,
                    item.effective_monthly_cost,
                    1 if item.passes_hard_filters else 0,
                    item.overall_score,
                    now,
                    payload,
                    raw.source,
                    raw.external_id,
                ),
            )
            return (False, is_price_drop)

    def mark_alerted(self, source: str, external_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE listings SET alerted = 1 WHERE source = ? AND external_id = ?",
                (source, external_id),
            )

    def get_passing_listings(self) -> List[EvaluatedListing]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT payload_json FROM listings
                WHERE passes_hard_filters = 1
                ORDER BY overall_score DESC, effective_monthly_cost ASC
                """
            ).fetchall()
        seen_keys = set()
        unique: List[EvaluatedListing] = []
        for r in rows:
            item = EvaluatedListing.model_validate_json(r[0])
            dedup_key = (
                item.listing.source,
                item.listing.title.strip().lower(),
                item.listing.monthly_rent,
            )
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)
            unique.append(item)
        return unique

    def export_reports(self, csv_path: str | Path, json_path: str | Path) -> int:
        """Export passing listings to CSV and JSON. Returns count exported."""
        items = self.get_passing_listings()
        csv_file = Path(csv_path)
        json_file = Path(json_path)
        csv_file.parent.mkdir(parents=True, exist_ok=True)
        json_file.parent.mkdir(parents=True, exist_ok=True)

        records = []
        for it in items:
            r = it.listing
            records.append(
                {
                    "overall_score": it.overall_score,
                    "source": r.source,
                    "title": r.title,
                    "area": r.area,
                    "postcode": r.postcode or "",
                    "monthly_rent": r.monthly_rent,
                    "bills_included": r.bills_included,
                    "effective_monthly_cost": it.effective_monthly_cost,
                    "commute_minutes": it.commute_minutes,
                    "commute_summary": it.commute_summary,
                    "flatmates_count": r.flatmates_count,
                    "bathrooms_count": r.bathrooms_count,
                    "ensuite": r.ensuite,
                    "min_term_months": r.min_term_months,
                    "space_score": it.space_score,
                    "matched_space_keywords": ", ".join(it.matched_space_keywords),
                    "safety_score": it.safety_score,
                    "tiffin_score": it.tiffin_score,
                    "car_recommendation": it.car_recommendation,
                    "url": r.url,
                }
            )

        with json_file.open("w", encoding="utf-8") as jf:
            json.dump(records, jf, indent=2)

        fieldnames = list(records[0].keys()) if records else [
            "overall_score",
            "source",
            "title",
            "area",
            "postcode",
            "monthly_rent",
            "bills_included",
            "effective_monthly_cost",
            "commute_minutes",
            "commute_summary",
            "flatmates_count",
            "bathrooms_count",
            "ensuite",
            "min_term_months",
            "space_score",
            "matched_space_keywords",
            "safety_score",
            "tiffin_score",
            "car_recommendation",
            "url",
        ]
        with csv_file.open("w", encoding="utf-8", newline="") as cf:
            writer = csv.DictWriter(cf, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(records)

        return len(records)
