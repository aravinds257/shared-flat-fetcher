"""Base scraper utilities and shared text/price parsing helpers."""

from __future__ import annotations

import logging
import re
import time
from abc import ABC, abstractmethod
from typing import List, Optional

import httpx

from tracker.config import SearchArea
from tracker.models import RawListing

logger = logging.getLogger(__name__)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-GB,en;q=0.9",
}


def parse_monthly_rent(price_text: str) -> Optional[int]:
    """Convert '£950 pcm' or '£220 pw' into an integer monthly rent."""
    if not price_text:
        return None
    cleaned = price_text.replace(",", "").lower()
    match = re.search(r"£\s*(\d+(?:\.\d+)?)", cleaned)
    if not match:
        return None
    amount = float(match.group(1))
    if "pw" in cleaned or "week" in cleaned:
        return round(amount * 52 / 12)
    return round(amount)


def detect_bills_included(text: str) -> Optional[bool]:
    """Infer whether bills are included from listing text."""
    lower = text.lower()
    if any(p in lower for p in ("bills inc", "bills included", "all bills", "inc. bills", "inc bills")):
        return True
    if any(p in lower for p in ("bills exc", "bills not included", "excluding bills", "plus bills")):
        return False
    return None


def detect_ensuite(text: str) -> bool:
    """Detect whether a room has an en-suite or private bathroom."""
    lower = text.lower()
    return any(k in lower for k in ("en-suite", "ensuite", "en suite", "private bathroom", "own bathroom"))


def detect_room_type(text: str) -> str:
    """Classify room type from title/description."""
    lower = text.lower()
    if detect_ensuite(lower):
        return "ensuite"
    if "studio" in lower:
        return "studio"
    if "single" in lower or "box room" in lower:
        return "single"
    if "double" in lower:
        return "double"
    return "unknown"


def extract_flatmates_count(text: str) -> Optional[int]:
    """Extract number of existing flatmates if mentioned (e.g., '2 flatmates', '3-bed flat')."""
    lower = text.lower()
    m = re.search(r"(\d+)\s*(?:existing\s*)?(?:flatmate|housemate|sharer|roommate)s?", lower)
    if m:
        return int(m.group(1))
    m_bed = re.search(r"(\d+)\s*[-\s]?bed(?:room)?\s*(?:flat|house|share|apartment)", lower)
    if m_bed:
        beds = int(m_bed.group(1))
        return max(0, beds - 1)
    return None


def extract_bathrooms_count(text: str) -> Optional[int]:
    """Extract bathroom count if mentioned."""
    lower = text.lower()
    m = re.search(r"(\d+)\s*bath(?:room)?s?", lower)
    if m:
        return int(m.group(1))
    if detect_ensuite(lower):
        return 2
    return None


def extract_min_term_months(text: str) -> Optional[int]:
    """Extract minimum tenancy term in months if mentioned."""
    lower = text.lower()
    if "no minimum term" in lower or "no min term" in lower:
        return 0
    m = re.search(
        r"(?:min(?:imum)?\.?\s*(?:term|stay|tenancy|contract|let)?\s*:?\s*)(\d+)\s*(?:month|mth|mo)s?",
        lower,
    )
    if m:
        return int(m.group(1))
    m_rev = re.search(r"(\d+)\s*(?:month|mth|mo)s?\s*(?:min(?:imum)?\.?|min\s+term)", lower)
    if m_rev:
        return int(m_rev.group(1))
    m_yr = re.search(r"(?:min(?:imum)?\.?\s*(?:term|stay|tenancy|contract)?\s*:?\s*)(\d+)\s*year", lower)
    if m_yr:
        return int(m_yr.group(1)) * 12
    return None


class BaseScraper(ABC):
    """Abstract base class for property scrapers."""

    source_name: str = "base"

    def __init__(self, timeout: int = 12, delay_seconds: float = 1.5) -> None:
        self.timeout = timeout
        self.delay_seconds = delay_seconds

    def fetch_html(self, url: str) -> Optional[str]:
        """Fetch HTML politely; returns None on HTTP/network errors."""
        try:
            with httpx.Client(headers=DEFAULT_HEADERS, timeout=self.timeout, follow_redirects=True) as client:
                resp = client.get(url)
                if resp.status_code != 200:
                    logger.warning("%s returned status %s for %s", self.source_name, resp.status_code, url)
                    return None
                return resp.text
        except httpx.HTTPError as exc:
            logger.warning("%s request failed for %s: %s", self.source_name, url, exc)
            return None
        finally:
            if self.delay_seconds > 0:
                time.sleep(self.delay_seconds)

    @abstractmethod
    def search_area(self, area: SearchArea, max_rent: int) -> List[RawListing]:
        """Search a single area and return normalized RawListing objects."""
