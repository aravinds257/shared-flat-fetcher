"""Telegram Bot notification sender."""

from __future__ import annotations

import html
import logging
from typing import Optional

import httpx

from tracker.models import EvaluatedListing

logger = logging.getLogger(__name__)


def format_telegram_message(item: EvaluatedListing, is_price_drop: bool = False) -> str:
    """Format an EvaluatedListing as a clean HTML message for Telegram."""
    r = item.listing
    badge = "📉 <b>PRICE DROP</b>" if is_price_drop else "🏠 <b>NEW MATCH</b>"
    bills_str = (
        "Bills included"
        if r.bills_included is True
        else ("Bills excluded (est. total)" if r.bills_included is False else "Bills unspecified")
    )
    flatmates_str = f"{r.flatmates_count}" if r.flatmates_count is not None else "?"
    baths_str = "En-suite" if r.ensuite else (f"{r.bathrooms_count} bath" if r.bathrooms_count else "?")
    commute_str = f"{item.commute_minutes} mins" if item.commute_minutes is not None else "Unknown"
    space_kw = ", ".join(item.matched_space_keywords) if item.matched_space_keywords else "Standard double"
    if r.min_term_months == 0:
        min_term_str = "No minimum"
    elif r.min_term_months is not None:
        min_term_str = f"{r.min_term_months} months"
    else:
        min_term_str = "Unspecified"

    lines = [
        f"{badge} | Score: <b>{item.overall_score}/100</b>",
        f"<b>{html.escape(r.title)}</b>",
        f"📍 {html.escape(r.area)} ({html.escape(r.postcode or '')}) — <i>{r.source.title()}</i>",
        f"💷 £{r.monthly_rent}/mo ({bills_str} → <b>£{item.effective_monthly_cost}/mo</b>)",
        f"🚇 Commute to EC4A 4AU: <b>{commute_str}</b> ({html.escape(item.commute_summary)})",
        f"👥 Flatmates: {flatmates_str} | 🚿 {baths_str} | 📅 Min Term: {min_term_str}",
        f"🖥️ Space: {item.space_score}/100 ({html.escape(space_kw)})",
        f"🛡️ Safety: {item.safety_score}/100 | 🍛 Tiffin: {item.tiffin_score}/100",
        f"🚗 {html.escape(item.car_recommendation)}",
        f"🔗 <a href=\"{html.escape(r.url)}\">View Listing</a>",
    ]
    return "\n".join(lines)


class TelegramNotifier:
    """Sends alerts via Telegram Bot API."""

    def __init__(self, bot_token: Optional[str], chat_id: Optional[str], timeout: int = 10) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.timeout = timeout

    @property
    def is_configured(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    def send(self, item: EvaluatedListing, is_price_drop: bool = False) -> bool:
        if not self.is_configured:
            logger.info("Telegram not configured; skipping alert for %s", item.listing.url)
            return False

        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": format_telegram_message(item, is_price_drop=is_price_drop),
            "parse_mode": "HTML",
            "disable_web_page_preview": False,
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(url, json=payload)
                if resp.status_code == 200:
                    return True
                logger.warning("Telegram API error %s: %s", resp.status_code, resp.text)
                return False
        except httpx.HTTPError as exc:
            logger.warning("Telegram send failed: %s", exc)
            return False
