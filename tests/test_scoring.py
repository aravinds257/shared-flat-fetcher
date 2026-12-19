"""Unit tests for hard filters and multi-criteria scoring."""

from tracker.config import AppConfig, EnrichmentConfig, ScoringConfig
from tracker.models import RawListing
from tracker.scoring import ListingEvaluator


def _make_config() -> AppConfig:
    return AppConfig(
        enrichment=EnrichmentConfig(enable_tfl_api=False, enable_police_api=False),
        scoring=ScoringConfig(
            min_alert_score=55,
            positive_space_keywords=["spacious", "desk", "en-suite"],
            negative_keywords=["small double", "mon-fri"],
            parking_keywords=["driveway", "resident permit"],
        ),
    )


def test_passing_listing_with_parking_and_desk() -> None:
    evaluator = ListingEvaluator(_make_config())
    raw = RawListing(
        source="spareroom",
        external_id="1",
        url="https://example.com/1",
        title="Spacious Double En-Suite",
        area="Ilford",
        postcode="IG1",
        monthly_rent=950,
        bills_included=True,
        room_type="ensuite",
        flatmates_count=2,
        bathrooms_count=2,
        ensuite=True,
        description="Large room with desk space and driveway parking.",
    )
    res = evaluator.evaluate(raw)
    assert res.passes_hard_filters is True
    assert res.effective_monthly_cost == 950
    assert res.commute_minutes == 24
    assert res.parking_available is True
    assert "Keep Car Viable" in res.car_recommendation
    assert res.overall_score >= 70


def test_bills_excluded_exceeds_budget() -> None:
    evaluator = ListingEvaluator(_make_config())
    raw = RawListing(
        source="openrent",
        external_id="2",
        url="https://example.com/2",
        title="Double Room",
        area="Forest Gate",
        postcode="E7",
        monthly_rent=920,
        bills_included=False,  # +130 => 1050 > 1000
        room_type="double",
        flatmates_count=1,
        bathrooms_count=1,
        description="Nice double room.",
    )
    res = evaluator.evaluate(raw)
    assert res.passes_hard_filters is False
    assert res.effective_monthly_cost == 1050
    assert any("exceeds £1000/mo" in r for r in res.filter_rejection_reasons)


def test_three_flatmates_requires_two_bathrooms_or_ensuite() -> None:
    evaluator = ListingEvaluator(_make_config())
    raw = RawListing(
        source="spareroom",
        external_id="3",
        url="https://example.com/3",
        title="Double Room in 4-bed flat",
        area="Stratford",
        postcode="E15",
        monthly_rent=900,
        bills_included=True,
        room_type="double",
        flatmates_count=3,
        bathrooms_count=1,
        ensuite=False,
        description="Good room.",
    )
    res = evaluator.evaluate(raw)
    assert res.passes_hard_filters is False
    assert any("2+ bathrooms" in r for r in res.filter_rejection_reasons)


def test_more_than_three_flatmates_rejected() -> None:
    evaluator = ListingEvaluator(_make_config())
    raw = RawListing(
        source="spareroom",
        external_id="4",
        url="https://example.com/4",
        title="Double Room",
        area="Ilford",
        postcode="IG1",
        monthly_rent=850,
        bills_included=True,
        room_type="double",
        flatmates_count=4,
        bathrooms_count=2,
        description="Big house.",
    )
    res = evaluator.evaluate(raw)
    assert res.passes_hard_filters is False
    assert any("exceeds max 3" in r for r in res.filter_rejection_reasons)


def test_min_term_exceeding_max_rejected() -> None:
    evaluator = ListingEvaluator(_make_config())
    raw = RawListing(
        source="openrent",
        external_id="5",
        url="https://example.com/5",
        title="Double Room",
        area="Ilford",
        postcode="IG1",
        monthly_rent=900,
        bills_included=True,
        room_type="double",
        flatmates_count=1,
        bathrooms_count=1,
        min_term_months=24,
        description="24 months minimum tenancy.",
    )
    res = evaluator.evaluate(raw)
    assert res.passes_hard_filters is False
    assert any("Minimum term 24m exceeds max 12m" in r for r in res.filter_rejection_reasons)
