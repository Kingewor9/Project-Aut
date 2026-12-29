"""Admin dashboard statistics and broadcast schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


TargetTier = Literal["all", "free", "starter", "pro", "agency"]


class TierCounts(BaseModel):
    free: int = 0
    starter: int = 0
    pro: int = 0
    agency: int = 0


class BroadcastSummary(BaseModel):
    id: str
    message: str
    target_tier: TargetTier
    total_targets: int
    sent_count: int
    failed_count: int
    created_at: datetime


class AdminStatsResponse(BaseModel):
    total_users: int
    total_channels: int
    active_channels: int
    total_content_generated: int
    content_generated_today: int
    tier_counts: TierCounts
    recent_broadcasts: list[BroadcastSummary] = []


class BroadcastRequest(BaseModel):
    message: str
    target_tier: TargetTier = "all"


class BroadcastResponse(BroadcastSummary):
    pass
