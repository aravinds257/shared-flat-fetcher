"""OpenRent scraper for rooms in shared flats and small flats."""

from __future__ import annotations

import logging
import re
from typing import List
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

from tracker.config import SearchArea
from tracker.models import RawListing
from tracker.scrapers.base import (
    BaseScraper,
    detect_bills_included,
    detect_ensuite,
    detect_room_type,
    extract_bathrooms_count,
    extract_flatmates_count,
    extract_min_term_months,
    parse_monthly_rent,
)

logger = logging.getLogger(__name__)

OPENRENT_BASE = "https://www.openrent.co.uk"


class OpenRentScraper(BaseScraper):
    """Scrapes OpenRent search results for rooms/shared flats."""

    source_name = "openrent"

    def build_search_url(self, area: SearchArea, max_rent: int) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", area.name.lower()).strip("-")
        term = quote_plus(f"{area.name} London")
        return (
            f"{OPENRENT_BASE}/properties-to-rent/{slug}-london"
            f"?term={term}&prices_max={max_rent}&rooms_only=true"
        )

    def parse_search_html(self, html: str, area: SearchArea) -> List[RawListing]:
        """Parse OpenRent property cards from HTML."""
        soup = BeautifulSoup(html, "lxml")
        cards = soup.select("a.pli, div.property-listing, div[data-property-id]")
        listings: List[RawListing] = []

        for card in cards:
            href = card.get("href")
            if not href:
                link_el = card.select_one("a[href*='/property-to-rent/']")
                href = str(link_el["href"]) if link_el and link_el.get("href") else None
            if not href:
                continue

            full_url = urljoin(OPENRENT_BASE, str(href))
            id_match = re.search(r"/(\d+)(?:\?|$)", full_url)
            ext_id = card.get("data-property-id") or (id_match.group(1) if id_match else full_url)

            title_el = card.select_one(".listing-title, h2, .banda")
            title = title_el.get_text(" ", strip=True) if title_el else card.get_text(" ", strip=True)[:80]

            price_el = card.select_one(".pim, .price, .rent")
            price_text = price_el.get_text(" ", strip=True) if price_el else card.get_text(" ", strip=True)
            monthly_rent = parse_monthly_rent(price_text)
            if monthly_rent is None:
                continue

            desc_el = card.select_one(".listing-desc, p")
            desc_text = desc_el.get_text(" ", strip=True) if desc_el else card.get_text(" ", strip=True)
            combined_text = f"{title} {price_text} {desc_text}"

            listings.append(
                RawListing(
                    source=self.source_name,
                    external_id=str(ext_id),
                    url=full_url,
                    title=title or f"OpenRent room in {area.name}",
                    area=area.name,
                    postcode=area.postcode,
                    monthly_rent=monthly_rent,
                    bills_included=detect_bills_included(combined_text),
                    room_type=detect_room_type(combined_text),
                    flatmates_count=extract_flatmates_count(combined_text),
                    bathrooms_count=extract_bathrooms_count(combined_text),
                    ensuite=detect_ensuite(combined_text),
                    min_term_months=extract_min_term_months(combined_text),
                    description=desc_text,
                )
            )

        return listings

    def search_area(self, area: SearchArea, max_rent: int) -> List[RawListing]:
        url = self.build_search_url(area, max_rent)
        html = self.fetch_html(url)
        if not html:
            return []
        results = self.parse_search_html(html, area)
        logger.info("OpenRent %s (%s): found %d listings", area.name, area.postcode, len(results))
        return results
