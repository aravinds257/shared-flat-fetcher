"""Property listing scrapers."""

from .base import BaseScraper
from .openrent import OpenRentScraper
from .spareroom import SpareRoomScraper

__all__ = ["BaseScraper", "SpareRoomScraper", "OpenRentScraper"]
