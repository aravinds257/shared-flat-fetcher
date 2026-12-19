"""Unit tests for SQLite persistence, CSV/JSON export, and Telegram formatting."""

import json
from pathlib import Path

from tracker.config import AppConfig, EnrichmentConfig
from tracker.models import RawListing
from tracker.notifier import format_telegram_message
from tracker.scoring import ListingEvaluator
from tracker.storage import ListingStore


def test_store_upsert_price_drop_and_export(tmp_path: Path) -> None:
    cfg = AppConfig(enrichment=EnrichmentConfig(enable_tfl_api=False, enable_police_api=False))
    evaluator = ListingEvaluator(cfg)
    store = ListingStore(tmp_path / "tracker.db")

    raw = RawListing(
        source="spareroom",
        external_id="100",
        url="https://example.com/100",
        title="Spacious Double Room",
        area="Ilford",
        postcode="IG1",
        monthly_rent=980,
        bills_included=True,
        room_type="double",
        flatmates_count=2,
        bathrooms_count=2,
        min_term_months=6,
        description="Desk space included.",
    )
    ev1 = evaluator.evaluate(raw)
    is_new, is_drop = store.upsert(ev1)
    assert is_new is True
    assert is_drop is False

    # Same price again -> not new, not drop
    is_new2, is_drop2 = store.upsert(ev1)
    assert is_new2 is False
    assert is_drop2 is False

    # Lower price -> price drop!
    raw.monthly_rent = 920
    ev2 = evaluator.evaluate(raw)
    is_new3, is_drop3 = store.upsert(ev2)
    assert is_new3 is False
    assert is_drop3 is True

    csv_path = tmp_path / "out.csv"
    json_path = tmp_path / "out.json"
    count = store.export_reports(csv_path, json_path)
    assert count == 1
    assert csv_path.exists()
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(data) == 1
    assert data[0]["monthly_rent"] == 920

    # Reposted listing with different external_id but same source/title/rent is deduplicated
    repost = raw.model_copy(update={"external_id": "101"})
    store.upsert(evaluator.evaluate(repost))
    assert len(store.get_passing_listings()) == 1

    msg = format_telegram_message(ev2, is_price_drop=True)
    assert "PRICE DROP" in msg
    assert "£920/mo" in msg
    assert "EC4A 4AU" in msg
    assert "Min Term: 6 months" in msg
