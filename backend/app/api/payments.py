"""Bachs one-time NGN payments API."""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.deps import get_current_user
from app.config.settings import settings
from app.models.user import UserModel
from app.services import payment_service

router = APIRouter(prefix="/payments", tags=["payments"])
logger = logging.getLogger(__name__)


class InitiatePaymentRequest(BaseModel):
    plan_tier: str
    duration_days: int = Field(ge=30, le=90)


@router.post("/initiate")
async def initiate_payment(
    body: InitiatePaymentRequest,
    current_user: UserModel = Depends(get_current_user),
):
    if body.duration_days not in {30, 90}:
        raise HTTPException(status_code=422, detail="Pass duration must be 30 or 90 days")
    try:
        checkout_url = await payment_service.initiate_payment(
            current_user.telegram_id,
            body.plan_tier,
            body.duration_days,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Bachs checkout initialization failed for Telegram user %s", current_user.telegram_id)
        raise HTTPException(status_code=502, detail="Could not initialize Bachs checkout") from exc
    return {"checkout_url": checkout_url}


@router.post("/webhook")
async def bachs_webhook(
    request: Request,
    x_bachs_timestamp: str | None = Header(default=None),
    x_bachs_signature_v2: str | None = Header(default=None),
):
    if not settings.bachs_webhook_secret:
        raise HTTPException(status_code=503, detail="Bachs webhook verification is not configured")
    raw_body = await request.body()
    if not payment_service.verify_webhook_signature(
        raw_body,
        x_bachs_timestamp or "",
        x_bachs_signature_v2 or "",
        settings.bachs_webhook_secret,
    ):
        raise HTTPException(status_code=401, detail="Invalid Bachs webhook signature")
    try:
        event = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Invalid webhook JSON") from exc
    if not isinstance(event, dict):
        raise HTTPException(status_code=400, detail="Webhook event must be a JSON object")

    event_type = event.get("type")
    if event_type == "collection.succeeded":
        await payment_service.process_successful_payment(event)
    elif event_type in {"collection.failed", "checkout.expired"}:
        checkout_id = (event.get("data") or {}).get("checkout_id")
        if checkout_id:
            from app.db.mongo import get_db

            await get_db().transactions.update_one(
                {"checkout_id": checkout_id, "status": "pending"},
                {"$set": {"status": "failed"}},
            )
    return {"ok": True}
