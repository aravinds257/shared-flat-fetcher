"""Commute estimation to Goldman Sachs International UK (EC4A 4AU)."""

from __future__ import annotations

import logging
from typing import Dict, Optional, Tuple
from urllib.parse import quote

import httpx

from tracker.config import AppConfig

logger = logging.getLogger(__name__)

# Precomputed door-to-desk estimates (minutes) to Plumtree Court (EC4A 4AU)
# Used as fallback when TfL API is unavailable or rate-limited.
AREA_COMMUTE_FALLBACK: Dict[str, Tuple[int, str]] = {
    "canary wharf": (13, "Elizabeth Line to Farringdon (~13m)"),
    "stratford": (16, "Elizabeth Line to Farringdon (~16m)"),
    "forest gate": (19, "Elizabeth Line to Farringdon (~19m)"),
    "greenwich": (20, "Thameslink to Blackfriars/City Thameslink (~20m)"),
    "woolwich": (21, "Elizabeth Line to Farringdon (~21m)"),
    "mill hill": (21, "Thameslink to Farringdon (~21m)"),
    "manor park": (22, "Elizabeth Line to Farringdon (~22m)"),
    "finsbury park": (23, "Thameslink / Piccadilly+Central (~23m)"),
    "ilford": (24, "Elizabeth Line to Farringdon (~24m)"),
    "abbey wood": (25, "Elizabeth Line to Farringdon (~25m)"),
    "lewisham": (26, "Southeastern/DLR to Blackfriars (~26m)"),
    "acton": (26, "Elizabeth Line to Farringdon (~26m)"),
    "east ham": (27, "H&C/District to Farringdon/Blackfriars (~27m)"),
    "seven kings": (27, "Elizabeth Line to Farringdon (~27m)"),
    "tooting": (28, "Thameslink to Blackfriars/City Thameslink (~28m)"),
    "goodmayes": (29, "Elizabeth Line to Farringdon (~29m)"),
    "ealing": (29, "Elizabeth Line to Farringdon (~29m)"),
    "wood green": (29, "Piccadilly + Central/walk (~29m)"),
    "blackheath": (30, "Southeastern to Blackfriars/City Thameslink (~30m)"),
    "mitcham": (31, "Thameslink to Blackfriars/City Thameslink (~31m)"),
    "southall": (31, "Elizabeth Line to Farringdon (~31m)"),
    "hendon": (32, "Thameslink to City Thameslink/Farringdon (~32m)"),
    "streatham": (32, "Thameslink to City Thameslink (~32m)"),
    "colindale": (32, "Northern Line + Central/walk (~32m)"),
    "romford": (33, "Elizabeth Line to Farringdon (~33m)"),
    "croydon": (33, "Thameslink to Farringdon/City Thameslink (~33m)"),
    "wembley": (34, "Bakerloo/Met to Farringdon (~34m)"),
    "kingsbury": (35, "Jubilee + Met/Elizabeth (~35m)"),
    "norbury": (35, "Southern + Thameslink/walk (~35m)"),
    "harrow": (38, "Metropolitan Line to Farringdon (~38m)"),
}


class CommuteEstimator:
    """Estimates public transit commute minutes to workplace postcode."""

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg
        self._cache: Dict[str, Tuple[Optional[int], str]] = {}

    def estimate(self, area: str, postcode: Optional[str]) -> Tuple[Optional[int], str]:
        cache_key = (postcode or area).strip().lower()
        if cache_key in self._cache:
            return self._cache[cache_key]

        if self.cfg.enrichment.enable_tfl_api and postcode:
            tfl_result = self._query_tfl(postcode)
            if tfl_result[0] is not None:
                self._cache[cache_key] = tfl_result
                return tfl_result

        area_key = area.strip().lower()
        if area_key in AREA_COMMUTE_FALLBACK:
            res = AREA_COMMUTE_FALLBACK[area_key]
            self._cache[cache_key] = res
            return res

        return (None, "Commute unknown")

    def _query_tfl(self, origin_postcode: str) -> Tuple[Optional[int], str]:
        dest = quote(self.cfg.workplace.postcode)
        origin = quote(origin_postcode)
        url = f"https://api.tfl.gov.uk/Journey/JourneyResults/{origin}/to/{dest}"
        params = {"time": "0830", "timeIs": "Arriving", "journeyPreference": "LeastTime"}
        if self.cfg.tfl_app_key:
            params["app_key"] = self.cfg.tfl_app_key

        try:
            with httpx.Client(timeout=self.cfg.enrichment.request_timeout_seconds) as client:
                resp = client.get(url, params=params)
                if resp.status_code != 200:
                    return (None, "TfL API unavailable")
                data = resp.json()
                journeys = data.get("journeys") or []
                if not journeys:
                    return (None, "No TfL route found")
                best = min(journeys, key=lambda j: j.get("duration", 999))
                duration = int(best["duration"])
                return (duration, f"TfL route ~{duration}m to {self.cfg.workplace.postcode}")
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            logger.debug("TfL lookup failed for %s: %s", origin_postcode, exc)
            return (None, "TfL lookup failed")
