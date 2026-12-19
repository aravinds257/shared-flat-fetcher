"""Hard filtering and multi-criteria scoring for room listings."""

from __future__ import annotations

from typing import List

from tracker.config import AppConfig
from tracker.enrichment.commute import CommuteEstimator
from tracker.enrichment.safety import SafetyScorer
from tracker.enrichment.tiffin import score_tiffin_access
from tracker.models import EvaluatedListing, RawListing


class ListingEvaluator:
    """Evaluates RawListing objects against user constraints and preferences."""

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg
        self.commute = CommuteEstimator(cfg)
        self.safety = SafetyScorer(cfg)

    def evaluate(self, listing: RawListing) -> EvaluatedListing:
        text = f"{listing.title} {listing.description}".lower()
        rejections: List[str] = []

        # 1. Effective monthly cost (inclusive of bills)
        if listing.bills_included is False:
            effective_cost = listing.monthly_rent + self.cfg.budget.estimated_monthly_bills_if_excluded
        else:
            effective_cost = listing.monthly_rent

        if effective_cost > self.cfg.budget.max_monthly_incl_bills:
            rejections.append(
                f"Effective cost £{effective_cost}/mo exceeds £{self.cfg.budget.max_monthly_incl_bills}/mo"
            )

        # 2. Room type & negative keywords
        if self.cfg.flatshare.require_double_room and listing.room_type == "single":
            rejections.append("Single/box room (need spacious double for desk + TV)")

        for neg in self.cfg.scoring.negative_keywords:
            if neg.lower() in text:
                rejections.append(f"Matched excluded keyword: '{neg}'")
                break

        # 3. Flatmates & bathroom ratio
        if listing.flatmates_count is not None and listing.flatmates_count > self.cfg.flatshare.max_flatmates:
            rejections.append(
                f"{listing.flatmates_count} flatmates exceeds max {self.cfg.flatshare.max_flatmates}"
            )

        if (
            listing.flatmates_count is not None
            and listing.flatmates_count > 2
            and not listing.ensuite
            and (
                listing.bathrooms_count is None
                or listing.bathrooms_count < self.cfg.flatshare.min_bathrooms_if_more_than_2_flatmates
            )
        ):
            rejections.append("More than 2 flatmates without 2+ bathrooms or en-suite")

        # 3b. Minimum tenancy term filter
        if (
            self.cfg.flatshare.max_acceptable_min_term_months is not None
            and listing.min_term_months is not None
            and listing.min_term_months > self.cfg.flatshare.max_acceptable_min_term_months
        ):
            rejections.append(
                f"Minimum term {listing.min_term_months}m exceeds max {self.cfg.flatshare.max_acceptable_min_term_months}m"
            )

        # 4. Commute <= 40 mins
        commute_mins, commute_summary = self.commute.estimate(listing.area, listing.postcode)
        if commute_mins is not None and commute_mins > self.cfg.workplace.max_commute_minutes:
            rejections.append(
                f"Commute {commute_mins}m exceeds max {self.cfg.workplace.max_commute_minutes}m"
            )

        # 5. Space score (TV + computer desk + bathroom comfort)
        matched_space = [kw for kw in self.cfg.scoring.positive_space_keywords if kw.lower() in text]
        space_score = min(100, 40 + len(matched_space) * 15 + (15 if listing.ensuite else 0))

        # 6. Safety & Indian tiffin
        safety_score, safety_summary = self.safety.score(listing.area, listing.lat, listing.lon)
        tiffin_score, tiffin_summary = score_tiffin_access(listing.area)

        # 7. Car / Parking viability
        parking_available = any(pk.lower() in text for pk in self.cfg.scoring.parking_keywords)
        if parking_available and (commute_mins is None or commute_mins <= self.cfg.workplace.max_commute_minutes):
            car_rec = "Keep Car Viable (Parking Mentioned)"
        else:
            car_rec = "Sell Car Recommended (No Parking Listed)"

        # 8. Overall weighted score (0-100)
        commute_component = (
            max(0, min(100, round(100 - (commute_mins - 15) * 2.5)))
            if commute_mins is not None
            else 50
        )
        budget_component = max(
            0, min(100, round(100 - max(0, effective_cost - 750) * 0.2))
        )
        overall_score = round(
            0.25 * space_score
            + 0.25 * commute_component
            + 0.20 * safety_score
            + 0.15 * tiffin_score
            + 0.15 * budget_component
            + (5 if parking_available else 0)
        )
        overall_score = max(0, min(100, overall_score))

        return EvaluatedListing(
            listing=listing,
            effective_monthly_cost=effective_cost,
            passes_hard_filters=len(rejections) == 0,
            filter_rejection_reasons=rejections,
            commute_minutes=commute_mins,
            commute_summary=commute_summary,
            safety_score=safety_score,
            safety_summary=safety_summary,
            tiffin_score=tiffin_score,
            tiffin_summary=tiffin_summary,
            space_score=space_score,
            matched_space_keywords=matched_space,
            parking_available=parking_available,
            car_recommendation=car_rec,
            overall_score=overall_score,
        )
