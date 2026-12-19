"""SpareRoom UK scraper for rooms in shared flats."""

from __future__ import annotations

import logging
import re
from typing import List
from urllib.parse import urlencode, urljoin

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

SPAREROOM_BASE = "https://www.spareroom.co.uk"


class SpareRoomScraper(BaseScraper):
    """Scrapes SpareRoom search results for double rooms in London."""

    source_name = "spareroom"

    def build_search_url(self, area: SearchArea, max_rent: int) -> str:
        params = {
            "action": "search",
            "flatshare_type": "offered",
            "search": area.postcode or area.name,
            "mode": "list",
            "max_rent": max_rent,
            "per": "pcm",
            "room_types": "double",
            "showme_rooms": "Y",
            "sort_by": "days_since_placed",
        }
        return f"{SPAREROOM_BASE}/flatshare/search.pl?{urlencode(params)}"

    def parse_search_html(self, html: str, area: SearchArea) -> List[RawListing]:
        """Parse SpareRoom search result cards from HTML."""
        soup = BeautifulSoup(html, "lxml")
        cards = soup.select("li.listing-result, article.listing-card, li[data-listing-id]")
        listings: List[RawListing] = []

        for card in cards:
            link_el = card.select_one("a.listing-card__link, h2 a, a[href*='flatshare_detail.pl']")
            if not link_el or not link_el.get("href"):
                continue

            href = str(link_el["href"])
            full_url = urljoin(SPAREROOM_BASE, href)
            id_match = re.search(r"flatshare_id=(\d+)", full_url)
            ext_id = card.get("data-listing-id") or (id_match.group(1) if id_match else full_url)

            title_el = card.select_one("h2, .listing-card__title")
            title = title_el.get_text(" ", strip=True) if title_el else link_el.get_text(" ", strip=True)
            price_el = card.select_one(".listing-card__price, .listingPrice, strong.listingPrice")
            price_text = price_el.get_text(" ", strip=True) if price_el else card.get_text(" ", strip=True)
            monthly_rent = parse_monthly_rent(price_text)
            if monthly_rent is None:
                continue

            desc_el = card.select_one(".listing-card__description, p.description, .listing-result__description")
            desc_text = desc_el.get_text(" ", strip=True) if desc_el else card.get_text(" ", strip=True)
            combined_text = f"{title} {price_text} {desc_text}"

            postcode_match = re.search(r"\b([A-Z]{1,2}\d[A-Z\d]?\s*\d?[A-Z]{0,2})\b", combined_text)
            postcode = postcode_match.group(1).strip() if postcode_match else area.postcode

            listings.append(
                RawListing(
                    source=self.source_name,
                    external_id=str(ext_id),
                    url=full_url,
                    title=title or f"Room in {area.name}",
                    area=area.name,
                    postcode=postcode,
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
        logger.info("SpareRoom %s (%s): found %d listings", area.name, area.postcode, len(results))
        return results
