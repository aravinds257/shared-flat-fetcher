"""Data models for property listings and evaluation results."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from pydantic import BaseModel, Field


class RawListing(BaseModel):
    """Normalized listing scraped from SpareRoom or OpenRent."""

    source: str  # "spareroom" or "openrent"
    external_id: str
    url: str
    title: str
    area: str
    postcode: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    monthly_rent: int
    bills_included: Optional[bool] = None
    room_type: str = "double"  # "double", "single", "ensuite", "studio", "unknown"
    flatmates_count: Optional[int] = None
    bathrooms_count: Optional[int] = None
    ensuite: bool = False
    furnished: Optional[str] = None  # "furnished", "unfurnished", "part-furnished", None
    available_from: Optional[str] = None
    min_term_months: Optional[int] = None
    description: str = ""
    scraped_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class EvaluatedListing(BaseModel):
    """Listing enriched with commute, safety, tiffin, car viability, and score."""

    listing: RawListing
    effective_monthly_cost: int
    passes_hard_filters: bool
    filter_rejection_reasons: List[str] = Field(default_factory=list)

    commute_minutes: Optional[int] = None
    commute_summary: str = "Unknown"

    safety_score: int = 50  # 0-100 (higher is safer)
    safety_summary: str = "Unknown"

    tiffin_score: int = 0  # 0-100
    tiffin_summary: str = "Unknown"

    space_score: int = 0  # 0-100
    matched_space_keywords: List[str] = Field(default_factory=list)

    parking_available: bool = False
    car_recommendation: str = "Sell Car Recommended"

    overall_score: int = 0  # 0-100
