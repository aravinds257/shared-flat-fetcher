"""CLI entrypoint for the London Room Tracker."""

from __future__ import annotations

import argparse
import logging
from typing import List

from tracker.config import AppConfig, load_config
from tracker.models import RawListing
from tracker.notifier import TelegramNotifier
from tracker.scoring import ListingEvaluator
from tracker.scrapers import OpenRentScraper, SpareRoomScraper
from tracker.storage import ListingStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("run_tracker")


def build_demo_listings() -> List[RawListing]:
    """Sample listings to verify filtering, scoring, and export without live scraping."""
    return [
        RawListing(
            source="spareroom",
            external_id="demo-1",
            url="https://www.spareroom.co.uk/flatshare/flatshare_detail.pl?flatshare_id=1001",
            title="Spacious Large Double En-Suite with Desk Space",
            area="Ilford",
            postcode="IG1 1AA",
            monthly_rent=950,
            bills_included=True,
            room_type="ensuite",
            flatmates_count=2,
            bathrooms_count=2,
            ensuite=True,
            description="Large double room with space for computer desk and TV. Driveway parking available.",
        ),
        RawListing(
            source="openrent",
            external_id="demo-2",
            url="https://www.openrent.co.uk/property-to-rent/london/2002",
            title="Double Room in 3-Bed Flat (2 Bathrooms) - Forest Gate",
            area="Forest Gate",
            postcode="E7 0AA",
            monthly_rent=860,
            bills_included=False,
            room_type="double",
            flatmates_count=2,
            bathrooms_count=2,
            ensuite=False,
            description="Spacious double room near Elizabeth Line, resident permit parking, great for WFH.",
        ),
        RawListing(
            source="spareroom",
            external_id="demo-3",
            url="https://www.spareroom.co.uk/flatshare/flatshare_detail.pl?flatshare_id=3003",
            title="Small Single Room in 5-Bed House",
            area="Stratford",
            postcode="E15 1AA",
            monthly_rent=800,
            bills_included=True,
            room_type="single",
            flatmates_count=4,
            bathrooms_count=1,
            ensuite=False,
            description="Compact single room, no desk space.",
        ),
    ]


def run_pipeline(cfg: AppConfig, dry_run: bool = False, demo: bool = False) -> None:
    evaluator = ListingEvaluator(cfg)
    store = ListingStore(cfg.storage.db_path)
    notifier = TelegramNotifier(cfg.telegram_bot_token, cfg.telegram_chat_id)

    raw_listings: List[RawListing] = []
    if demo:
        logger.info("Running in DEMO mode with sample listings.")
        raw_listings = build_demo_listings()
    else:
        scrapers = [
            SpareRoomScraper(timeout=cfg.enrichment.request_timeout_seconds),
            OpenRentScraper(timeout=cfg.enrichment.request_timeout_seconds),
        ]
        # Fetch up to max_monthly_incl_bills (allows bills-included up to £1000)
        max_fetch_rent = cfg.budget.max_monthly_incl_bills
        for area in cfg.search_areas:
            for scraper in scrapers:
                raw_listings.extend(scraper.search_area(area, max_fetch_rent))

    logger.info("Fetched %d raw listings; evaluating...", len(raw_listings))
    alerts_sent = 0
    passed_count = 0

    for raw in raw_listings:
        evaluated = evaluator.evaluate(raw)
        is_new, is_price_drop = store.upsert(evaluated)

        if evaluated.passes_hard_filters:
            passed_count += 1
            should_alert = (
                (is_new or is_price_drop)
                and evaluated.overall_score >= cfg.scoring.min_alert_score
            )
            if should_alert and not dry_run:
                if notifier.send(evaluated, is_price_drop=is_price_drop):
                    store.mark_alerted(raw.source, raw.external_id)
                    alerts_sent += 1

    exported = store.export_reports(cfg.storage.csv_export_path, cfg.storage.json_export_path)
    logger.info(
        "Done. Passing this run: %d | Alerts sent: %d | Total exported: %d (%s, %s)",
        passed_count,
        alerts_sent,
        exported,
        cfg.storage.csv_export_path,
        cfg.storage.json_export_path,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="London Room & Flatshare Tracker")
    parser.add_argument("--config", default="config.yaml", help="Path to config.yaml")
    parser.add_argument("--dry-run", action="store_true", help="Do not send Telegram alerts")
    parser.add_argument("--demo", action="store_true", help="Run pipeline against sample demo listings")
    args = parser.parse_args()

    cfg = load_config(config_path=args.config)
    run_pipeline(cfg, dry_run=args.dry_run, demo=args.demo)


if __name__ == "__main__":
    main()
