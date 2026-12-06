"""Area safety scoring using UK Police Data API and baseline heuristics."""

from __future__ import annotations

import logging
from typing import Dict, Optional, Tuple

import httpx

from tracker.config import AppConfig

logger = logging.getLogger(__name__)

# Baseline safety scores (0-100, higher is safer) for target corridors
AREA_SAFETY_BASELINE: Dict[str, Tuple[int, str]] = {
    "canary wharf": (82, "Very low crime / well-patrolled Docklands estate"),
    "greenwich": (74, "Moderate-low crime (residential SE10)"),
    "woolwich": (61, "Moderate crime (Royal Arsenal / Elizabeth Line hub quieter)"),
    "blackheath": (80, "Low crime (quiet residential SE3)"),
    "mill hill": (79, "Low crime (suburban North-West NW7)"),
    "ealing": (78, "Low-moderate crime (residential West London)"),
    "goodmayes": (68, "Moderate-low crime (suburban IG3)"),
    "romford": (62, "Moderate crime (suburban streets quieter than town centre)"),
    "east ham": (60, "Moderate crime (busy residential E6)"),
    "abbey wood": (65, "Moderate-low crime (quiet residential SE2)"),
    "lewisham": (60, "Moderate crime (residential pockets quieter)"),
    "tooting": (68, "Moderate-low crime (lively residential SW17)"),
    "mitcham": (64, "Moderate crime (suburban CR4)"),
    "colindale": (70, "Moderate-low crime (modern residential NW9)"),
    "kingsbury": (72, "Moderate-low crime (suburban NW9)"),
    "harrow": (76, "Low-moderate crime (suburban North-West)"),
    "hendon": (74, "Moderate-low crime (residential NW4)"),
    "acton": (68, "Moderate crime (busy West London hub)"),
    "streatham": (66, "Moderate crime (varies by street)"),
    "norbury": (67, "Moderate crime (suburban South)"),
    "forest gate": (64, "Moderate crime (improving residential E7)"),
    "manor park": (63, "Moderate crime"),
    "seven kings": (66, "Moderate-low crime (residential IG3)"),
    "ilford": (60, "Moderate-high near town centre; quieter off-high-street"),
    "stratford": (58, "Higher footfall/town centre crime; East Village safer"),
    "wembley": (62, "Moderate crime (quieter away from stadium)"),
    "southall": (61, "Moderate crime"),
    "finsbury park": (59, "Busy interchange; residential streets quieter"),
    "wood green": (57, "Higher town-centre crime"),
    "croydon": (56, "Higher town-centre crime; South/East Croydon quieter"),
}


class SafetyScorer:
    """Scores neighborhood safety via data.police.uk or baseline area ratings."""

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg
        self._cache: Dict[str, Tuple[int, str]] = {}

    def score(self, area: str, lat: Optional[float], lon: Optional[float]) -> Tuple[int, str]:
        if lat is not None and lon is not None and self.cfg.enrichment.enable_police_api:
            key = f"{lat:.3f},{lon:.3f}"
            if key in self._cache:
                return self._cache[key]
            res = self._query_police_api(lat, lon)
            if res is not None:
                self._cache[key] = res
                return res

        area_key = area.strip().lower()
        return AREA_SAFETY_BASELINE.get(area_key, (60, "Baseline estimate (no street coords)"))

    def _query_police_api(self, lat: float, lon: float) -> Optional[Tuple[int, str]]:
        url = "https://data.police.uk/api/crimes-street/all-crime"
        try:
            with httpx.Client(timeout=self.cfg.enrichment.request_timeout_seconds) as client:
                resp = client.get(url, params={"lat": lat, "lng": lon})
                if resp.status_code != 200:
                    return None
                crimes = resp.json()
                count = len(crimes)
                # Typical 1-mile London radius ranges from ~150 (very quiet) to ~1500+ (busy centre)
                score = max(15, min(95, round(100 - (count / 18))))
                return (score, f"{count} street incidents last month (data.police.uk)")
        except (httpx.HTTPError, ValueError) as exc:
            logger.debug("Police API lookup failed for (%s, %s): %s", lat, lon, exc)
            return None
