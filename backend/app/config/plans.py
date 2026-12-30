"""
Centralized subscription plan definitions.

All plan limits, prices, and metadata live here.
Change these values to update the entire system — nothing else needs updating.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class Plan:
    id: str                         # e.g. "free", "starter", "pro", "agency"
    name: str                       # Display name
    max_channels: int               # Number of channels allowed
    posts_per_channel: int          # AI posts per channel per month
    max_post_characters: int        # Maximum characters in one generated post
    emails_per_channel: int         # Email campaigns per channel per month
    max_email_characters: int       # Maximum characters in one generated email
    price_stars: int                # Telegram Stars price (0 = free)
    price_label: str                # Human-readable price
    features: list[str] = field(default_factory=list)

    @property
    def total_posts(self) -> int:
        return self.max_channels * self.posts_per_channel


# ─── Plan Definitions ─────────────────────────────────────────────────────────
PLANS: dict[str, Plan] = {
    "free": Plan(
        id="free",
        name="Free",
        max_channels=1,
        posts_per_channel=25,
        max_post_characters=750,
        emails_per_channel=5,
        max_email_characters=1200,
        price_stars=0,
        price_label="Free",
        features=[
            "1 Telegram channel",
            "25 AI posts / month",
            "5 AI emails / channel / month (up to 1,200 characters each)",
            "Basic scheduling",
        ],
    ),
    "starter": Plan(
        id="starter",
        name="Starter",
        max_channels=1,
        posts_per_channel=90,
        max_post_characters=1500,
        emails_per_channel=15,
        max_email_characters=2000,
        price_stars=500,
        price_label="500 Stars / month",
        features=[
            "1 Telegram channel",
            "90 AI posts / month",
            "15 AI emails / channel / month (up to 2,000 characters each)",
            "Full scheduling",
            "Approval mode",
        ],
    ),
    "pro": Plan(
        id="pro",
        name="Pro",
        max_channels=3,
        posts_per_channel=150,
        max_post_characters=2500,
        emails_per_channel=30,
        max_email_characters=4500,
        price_stars=750,
        price_label="750 Stars / month",
        features=[
            "3 Telegram channels",
            "150 AI posts / channel / month",
            "30 AI emails / channel / month (up to 4,500 characters each)",
            "Auto-publish mode",
            "Priority support",
        ],
    ),
    "agency": Plan(
        id="agency",
        name="Agency",
        max_channels=10,
        posts_per_channel=150,
        max_post_characters=4000,
        emails_per_channel=50,
        max_email_characters=9000,
        price_stars=1500,
        price_label="1,500 Stars / month",
        features=[
            "10 Telegram channels",
            "150 AI posts / channel / month",
            "50 AI emails / channel / month (up to 9,000 characters each)",
            "Auto-publish mode",
            "Multi-channel management",
            "Priority support",
        ],
    ),
}

DEFAULT_PLAN_ID = "free"


def get_plan(plan_id: str) -> Plan:
    """Return a Plan by ID, falling back to free."""
    return PLANS.get(plan_id, PLANS[DEFAULT_PLAN_ID])


def get_post_character_limit(plan: Plan, selected_limit: int | None = None) -> int:
    """Return the selected post limit without exceeding the user's plan."""
    if selected_limit is None:
        return plan.max_post_characters
    return min(selected_limit, plan.max_post_characters)
