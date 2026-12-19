"""Configuration loader for London Room Tracker."""

from __future__ import annotations

import os
from pathlib import Path
from typing import List, Optional

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field


class WorkplaceConfig(BaseModel):
    name: str = "Goldman Sachs International UK (Plumtree Court)"
    postcode: str = "EC4A 4AU"
    lat: float = 51.5158
    lon: float = -0.1059
    max_commute_minutes: int = 40


class BudgetConfig(BaseModel):
    max_monthly_incl_bills: int = 1000
    estimated_monthly_bills_if_excluded: int = 130


class FlatshareConfig(BaseModel):
    max_flatmates: int = 3
    min_bathrooms_if_more_than_2_flatmates: int = 2
    require_double_room: bool = True
    max_acceptable_min_term_months: Optional[int] = 12


class ScoringConfig(BaseModel):
    min_alert_score: int = 55
    positive_space_keywords: List[str] = Field(default_factory=list)
    negative_keywords: List[str] = Field(default_factory=list)
    parking_keywords: List[str] = Field(default_factory=list)


class SearchArea(BaseModel):
    name: str
    postcode: str
    corridor: str = ""


class EnrichmentConfig(BaseModel):
    enable_tfl_api: bool = True
    enable_police_api: bool = True
    request_timeout_seconds: int = 12


class StorageConfig(BaseModel):
    db_path: str = "data/tracker.db"
    csv_export_path: str = "data/listings.csv"
    json_export_path: str = "data/listings.json"


class AppConfig(BaseModel):
    workplace: WorkplaceConfig = Field(default_factory=WorkplaceConfig)
    budget: BudgetConfig = Field(default_factory=BudgetConfig)
    flatshare: FlatshareConfig = Field(default_factory=FlatshareConfig)
    scoring: ScoringConfig = Field(default_factory=ScoringConfig)
    search_areas: List[SearchArea] = Field(default_factory=list)
    enrichment: EnrichmentConfig = Field(default_factory=EnrichmentConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    tfl_app_key: Optional[str] = None


def load_config(config_path: str | Path = "config.yaml", env_path: str | Path = ".env") -> AppConfig:
    """Load YAML config and environment variables into a validated AppConfig."""
    load_dotenv(dotenv_path=env_path, override=False)
    path = Path(config_path)
    raw = {}
    if path.exists():
        with path.open("r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}

    cfg = AppConfig.model_validate(raw)
    cfg.telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN") or None
    cfg.telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID") or None
    cfg.tfl_app_key = os.getenv("TFL_APP_KEY") or None
    return cfg
