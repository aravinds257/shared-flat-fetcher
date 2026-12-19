"""Unit tests for scraper helpers and HTML parsers."""

from tracker.config import SearchArea
from tracker.scrapers.base import (
    detect_bills_included,
    extract_bathrooms_count,
    extract_flatmates_count,
    extract_min_term_months,
    parse_monthly_rent,
)
from tracker.scrapers.openrent import OpenRentScraper
from tracker.scrapers.spareroom import SpareRoomScraper


def test_parse_monthly_rent_pcm_and_pw() -> None:
    assert parse_monthly_rent("£950 pcm") == 950
    assert parse_monthly_rent("£1,000 pcm") == 1000
    assert parse_monthly_rent("£200 pw") == 867
    assert parse_monthly_rent("POA") is None


def test_bills_and_flatmates_extraction() -> None:
    assert detect_bills_included("Double room, all bills included") is True
    assert detect_bills_included("£850 pcm excluding bills") is False
    assert detect_bills_included("Nice room in E7") is None
    assert extract_flatmates_count("Share with 2 flatmates") == 2
    assert extract_flatmates_count("3-bed flat near station") == 2
    assert extract_bathrooms_count("3-bed flat with 2 bathrooms") == 2
    assert extract_min_term_months("Minimum term: 6 months") == 6
    assert extract_min_term_months("12 month minimum stay") == 12
    assert extract_min_term_months("No minimum term") == 0
    assert extract_min_term_months("Spacious double room") is None


def test_spareroom_html_parsing() -> None:
    html = """
    <ul>
      <li class="listing-result" data-listing-id="12345">
        <h2><a href="/flatshare/flatshare_detail.pl?flatshare_id=12345">Spacious Double En-Suite</a></h2>
        <strong class="listingPrice">£950 pcm</strong>
        <p class="description">Bills included, 2 flatmates, desk space, driveway parking in IG1 1AA.</p>
      </li>
    </ul>
    """
    scraper = SpareRoomScraper(delay_seconds=0)
    area = SearchArea(name="Ilford", postcode="IG1")
    results = scraper.parse_search_html(html, area)
    assert len(results) == 1
    assert results[0].external_id == "12345"
    assert results[0].monthly_rent == 950
    assert results[0].bills_included is True
    assert results[0].ensuite is True
    assert results[0].flatmates_count == 2


def test_openrent_html_parsing() -> None:
    html = """
    <div>
      <a class="pli" href="/property-to-rent/london/98765">
        <span class="listing-title">Large Double Room in 2-Bed Flat</span>
        <span class="pim">£900 pcm</span>
        <p class="listing-desc">All bills inc, 2 bathrooms, resident permit parking.</p>
      </a>
    </div>
    """
    scraper = OpenRentScraper(delay_seconds=0)
    area = SearchArea(name="Forest Gate", postcode="E7")
    results = scraper.parse_search_html(html, area)
    assert len(results) == 1
    assert results[0].external_id == "98765"
    assert results[0].monthly_rent == 900
    assert results[0].bills_included is True
    assert results[0].bathrooms_count == 2
