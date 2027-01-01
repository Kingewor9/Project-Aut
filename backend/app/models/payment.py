"""Bachs payment transaction document model."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional

from bson import ObjectId
from pydantic import BaseModel, Field

from app.models.user import PyObjectId


class PaymentTransactionModel(BaseModel):
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    tx_ref: str
    telegram_id: int
    plan_tier: Literal["starter", "pro", "agency"]
    duration_days: Literal[30, 90]
    amount_ngn: int
    status: Literal["pending", "processing", "completed", "failed"] = "pending"
    checkout_id: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}
