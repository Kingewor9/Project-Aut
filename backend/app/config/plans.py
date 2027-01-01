"""
Centralized subscription plan definitions.

All plan limits, prices, and metadata live here.
Change these values to update the entire system — nothing else needs updating.
"""
from __future__ import annotations

from dataclasses import dataclass, field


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
    price_30_days_ngn: int
    price_90_days_ngn: int
    max_total_test_posts: int | None = None
    allow_scheduling: bool = True
    allow_auto_publish: bool = True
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
        price_30_days_ngn=0,
        price_90_days_ngn=0,
        max_total_test_posts=5,
        allow_scheduling=False,
        allow_auto_publish=False,
        features=[
            "1 active channel",
            "5 test posts total",
            "750 characters per Telegram / WhatsApp post",
            "1,200 characters per email",
            "Instant manual generation only",
        ],
    ),
    "starter": Plan(
        id="starter",
        name="Starter",
        max_channels=1,
        posts_per_channel=90,
        max_post_characters=750,
        emails_per_channel=15,
        max_email_characters=2000,
        price_stars=500,
        price_label="₦15,000 / 30 days",
        price_30_days_ngn=15000,
        price_90_days_ngn=40000,
        features=[
            "1 active channel",
            "750 characters per Telegram / WhatsApp post",
            "2,000 characters per email",
            "Daily auto-scheduling",
            "Telegram & WhatsApp formats",
        ],
    ),
    "pro": Plan(
        id="pro",
        name="Pro",
        max_channels=3,
        posts_per_channel=150,
        max_post_characters=1500,
        emails_per_channel=30,
        max_email_characters=4500,
        price_stars=750,
        price_label="₦35,000 / 30 days",
        price_30_days_ngn=35000,
        price_90_days_ngn=95000,
        allow_auto_publish=False,
        features=[
            "Up to 3 active channels",
            "1,500 characters per Telegram / WhatsApp post",
            "4,500 characters per email",
            "Telegram, WhatsApp & Email PDF",
            "Review-before-post mode",
        ],
    ),
    "agency": Plan(
        id="agency",
        name="Agency",
        max_channels=10,
        posts_per_channel=150,
        max_post_characters=2500,
        emails_per_channel=50,
        max_email_characters=9000,
        price_stars=1500,
        price_label="₦70,000 / 30 days",
        price_30_days_ngn=70000,
        price_90_days_ngn=190000,
        features=[
            "Up to 10 active channels",
            "2,500 characters per Telegram / WhatsApp post",
            "9,000 characters per email",
            "Telegram, WhatsApp & Email PDF",
            "Multi-client workspaces",
            "Full auto-publish & review modes",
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
