"""Bachs one-time NGN pass payments."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from urllib.parse import urlparse

import httpx
from pymongo import ReturnDocument

from app.config.plans import PLANS
from app.config.settings import settings
from app.db.mongo import get_db
from app.services import telegram_bot_service

logger = logging.getLogger(__name__)
PAID_TIERS = {"starter", "pro", "agency"}


def expected_amount(plan_tier: str, duration_days: int) -> int:
    if plan_tier not in PAID_TIERS or duration_days not in {30, 90}:
        raise ValueError("Choose a paid plan and a 30- or 90-day pass")
    plan = PLANS[plan_tier]
    return plan.price_30_days_ngn if duration_days == 30 else plan.price_90_days_ngn


async def initiate_payment(
    telegram_id: int, plan_tier: str, duration_days: int
) -> str:
    if not settings.bachs_api_key:
        raise RuntimeError("Bachs payments are not configured")
    amount = expected_amount(plan_tier, duration_days)
    db = get_db()
    user = await db.users.find_one({"telegram_id": telegram_id}, {"_id": 1})
    if not user:
        raise ValueError("The authenticated Telegram user could not be found")

    now = datetime.now(timezone.utc)
    tx_ref = f"automata_{telegram_id}_{uuid.uuid4().hex}"
    await db.transactions.insert_one({
        "tx_ref": tx_ref,
        "telegram_id": telegram_id,
        "user_id": str(user["_id"]),
        "plan_tier": plan_tier,
        "duration_days": duration_days,
        "amount_ngn": amount,
        "status": "pending",
        "created_at": now,
    })

    base_url = settings.bachs_api_base_url.rstrip("/")
    mini_app_url = settings.telegram_mini_app_url.rstrip("/")
    payload = {
        "pricing": {"currency": "NGN", "amount": f"{amount}.00"},
        "payment_method_types": ["NGN_CARD", "NGN_BANK_TRANSFER", "NGN_OPAY"],
        "metadata": {
            "telegram_id": str(telegram_id),
            "plan_tier": plan_tier,
            "duration_days": duration_days,
            "tx_ref": tx_ref,
        },
    }
    if mini_app_url:
        payload["success_url"] = f"{mini_app_url}/settings/plans"
        payload["cancel_url"] = f"{mini_app_url}/settings/plans"

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                f"{base_url}/v1/checkout-sessions",
                headers={
                    "Authorization": f"Bearer {settings.bachs_api_key}",
                    "Content-Type": "application/json",
                    "Idempotency-Key": tx_ref,
                },
                json=payload,
            )
            response.raise_for_status()
            checkout = response.json()
        checkout_id = checkout.get("checkout_id")
        checkout_url = checkout.get("checkout_url")
        checkout_host = urlparse(checkout_url or "")
        if (
            not checkout_id
            or checkout_host.scheme != "https"
            or not checkout_host.hostname
            or not (
                checkout_host.hostname == "bachs.io"
                or checkout_host.hostname.endswith(".bachs.io")
            )
        ):
            raise RuntimeError("Bachs returned an incomplete checkout session")
        await db.transactions.update_one(
            {"tx_ref": tx_ref, "status": "pending"},
            {"$set": {"checkout_id": checkout_id}},
        )
        return checkout_url
    except Exception:
        await db.transactions.update_one(
            {"tx_ref": tx_ref, "status": "pending"},
            {"$set": {"status": "failed", "updated_at": datetime.now(timezone.utc)}},
        )
        raise


def verify_webhook_signature(raw_body: bytes, timestamp: str, signature_v2: str, secret: str) -> bool:
    import hashlib
    import hmac
    import time

    if not timestamp or not signature_v2 or not secret:
        return False
    try:
        sent_at = int(timestamp)
    except ValueError:
        return False
    if abs(time.time() - sent_at) > 300:
        return False
    try:
        parts = [part.strip().split("=", 1) for part in signature_v2.split(",")]
        timestamps = [value for key, value in parts if key == "t"]
        signatures = [value for key, value in parts if key == "v1"]
    except ValueError:
        return False
    if str(sent_at) not in timestamps:
        return False
    expected = hmac.new(
        secret.encode("utf-8"),
        str(sent_at).encode("ascii") + b"." + raw_body,
        hashlib.sha256,
    ).hexdigest()
    return any(hmac.compare_digest(expected, signature) for signature in signatures)


async def process_successful_payment(event: dict[str, Any]) -> bool:
    data = event.get("data") or {}
    checkout_id = data.get("checkout_id")
    if not checkout_id or data.get("status") != "SUCCEEDED":
        return False

    db = get_db()
    transaction = await db.transactions.find_one({"checkout_id": checkout_id})
    if not transaction or transaction.get("status") != "pending":
        return False

    expected = transaction["amount_ngn"]
    try:
        paid_amount = Decimal(str(data.get("amount", "")))
    except Exception:
        logger.warning("Bachs payment has invalid amount for checkout %s", checkout_id)
        await db.transactions.update_one(
            {"_id": transaction["_id"], "status": "pending"},
            {"$set": {"status": "failed", "updated_at": datetime.now(timezone.utc)}},
        )
        return False
    if data.get("currency") != "NGN" or paid_amount != Decimal(expected):
        logger.error("Bachs amount/currency mismatch for checkout %s", checkout_id)
        await db.transactions.update_one(
            {"_id": transaction["_id"], "status": "pending"},
            {"$set": {"status": "failed", "updated_at": datetime.now(timezone.utc)}},
        )
        return False

    now = datetime.now(timezone.utc)
    claimed = await db.transactions.find_one_and_update(
        {"_id": transaction["_id"], "status": "pending"},
        {"$set": {
            "status": "processing",
            "processing_at": now,
            "webhook_data": data,
            "updated_at": now,
        }},
        return_document=ReturnDocument.AFTER,
    )
    if not claimed:
        return False

    return await _complete_claimed_payment(claimed)


async def _complete_claimed_payment(transaction: dict[str, Any]) -> bool:
    db = get_db()
    now = datetime.now(timezone.utc)
    user_filter: dict[str, Any] = {
        "telegram_id": transaction["telegram_id"],
        "last_tx_ref": {"$ne": transaction["tx_ref"]},
    }
    user = await db.users.find_one(user_filter)
    if not user:
        already_applied = await db.users.find_one({
            "telegram_id": transaction["telegram_id"],
            "last_tx_ref": transaction["tx_ref"],
        })
        if already_applied:
            user = already_applied
        else:
            await db.transactions.update_one(
                {"_id": transaction["_id"], "status": "processing"},
                {"$set": {"status": "failed", "updated_at": now}},
            )
            logger.error("Cannot grant pass; user missing for transaction %s", transaction["tx_ref"])
            return False

    if user.get("last_tx_ref") == transaction["tx_ref"]:
        new_expiry = user.get("plan_expires_at")
    else:
        expiry = user.get("plan_expires_at")
        if (
            user.get("plan_tier") == transaction["plan_tier"]
            and expiry is not None
            and expiry > now
        ):
            new_expiry = expiry + timedelta(days=transaction["duration_days"])
        else:
            new_expiry = now + timedelta(days=transaction["duration_days"])

        updated_user = await db.users.find_one_and_update(
            user_filter,
            {"$set": {
                "plan_tier": transaction["plan_tier"],
                "plan_expires_at": new_expiry,
                "reminder_sent_3d": False,
                "last_tx_ref": transaction["tx_ref"],
                "updated_at": now,
            }},
            return_document=ReturnDocument.AFTER,
        )
        if not updated_user:
            already_applied = await db.users.find_one({
                "telegram_id": transaction["telegram_id"],
                "last_tx_ref": transaction["tx_ref"],
            })
            if not already_applied:
                await db.transactions.update_one(
                    {"_id": transaction["_id"], "status": "processing"},
                    {"$set": {"status": "failed", "updated_at": now}},
                )
                return False
            user = already_applied
            new_expiry = user.get("plan_expires_at")

    if new_expiry is None:
        await db.transactions.update_one(
            {"_id": transaction["_id"], "status": "processing"},
            {"$set": {"status": "failed", "updated_at": now}},
        )
        logger.error("Pass expiry missing for transaction %s", transaction["tx_ref"])
        return False

    await db.transactions.update_one(
        {"_id": transaction["_id"], "status": "processing"},
        {"$set": {"status": "completed", "completed_at": now, "updated_at": now}},
    )
    await db.subscriptions.update_one(
        {"user_id": str(user["_id"])},
        {"$set": {
            "plan_id": transaction["plan_tier"],
            "status": "active",
            "started_at": now,
            "renews_at": new_expiry,
            "expires_at": new_expiry,
            "updated_at": now,
            "last_tx_ref": transaction["tx_ref"],
        }, "$setOnInsert": {"user_id": str(user["_id"]), "created_at": now}},
        upsert=True,
    )

    try:
        result = await telegram_bot_service.send_message(
            transaction["telegram_id"],
            f"✅ <b>{PLANS[transaction['plan_tier']].name} pass activated</b>\n\n"
            f"Your {transaction['duration_days']}-day pass is active until "
            f"<b>{new_expiry.strftime('%B %d, %Y at %H:%M UTC')}</b>.",
            reply_markup=_billing_button(),
        )
        if not result.get("ok"):
            logger.error("Pass confirmation failed for transaction %s: %s", transaction["tx_ref"], result)
    except Exception:
        logger.exception("Could not send confirmation for transaction %s", transaction["tx_ref"])
    return True


async def recover_processing_payments() -> None:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(minutes=5)
    cursor = get_db().transactions.find({
        "status": "processing",
        "processing_at": {"$lte": cutoff},
        "webhook_data": {"$exists": True},
    })
    async for transaction in cursor:
        try:
            await _complete_claimed_payment(transaction)
        except Exception:
            logger.exception("Could not recover payment transaction %s", transaction["tx_ref"])


def _billing_button() -> dict[str, Any] | None:
    if not settings.telegram_mini_app_url:
        return None
    return {"inline_keyboard": [[{
        "text": "Manage billing",
        "web_app": {"url": f"{settings.telegram_mini_app_url.rstrip('/')}/settings/plans"},
    }]]}


async def process_expired_passes() -> None:
    now = datetime.now(timezone.utc)
    db = get_db()
    async for user in db.users.find({
        "plan_tier": {"$ne": "free"},
        "plan_expires_at": {"$lte": now},
    }):
        updated = await db.users.find_one_and_update(
            {
                "_id": user["_id"],
                "plan_tier": {"$ne": "free"},
                "plan_expires_at": {"$lte": now},
            },
            {"$set": {
                "plan_tier": "free",
                "plan_expires_at": None,
                "reminder_sent_3d": False,
                "updated_at": now,
            }},
            return_document=ReturnDocument.AFTER,
        )
        if not updated:
            continue
        free_plan = PLANS["free"]
        active_channels = db.channels.find({
            "user_id": str(user["_id"]),
            "automation_status": "active",
        }).sort("created_at", 1)
        kept = 0
        async for channel in active_channels:
            if kept < free_plan.max_channels:
                kept += 1
                continue
            await db.channels.update_one(
                {"_id": channel["_id"], "automation_status": "active"},
                {"$set": {
                    "automation_status": "paused",
                    "updated_at": now,
                }},
            )
        await db.subscriptions.update_one(
            {"user_id": str(user["_id"])},
            {"$set": {
                "plan_id": "free",
                "status": "expired",
                "expires_at": None,
                "renews_at": None,
                "updated_at": now,
            }},
        )
        result = await telegram_bot_service.send_message(
            user["telegram_id"],
            "⏳ <b>Your Automata pass has expired</b>\n\n"
            "Your settings are saved. Renew your pass to resume your channels.",
            reply_markup=_billing_button(),
        )
        if not result.get("ok"):
            logger.error("Pass expiration notice failed for user %s: %s", user["telegram_id"], result)


async def send_pass_expiry_reminders() -> None:
    now = datetime.now(timezone.utc)
    db = get_db()
    async for user in db.users.find({
        "plan_tier": {"$ne": "free"},
        "plan_expires_at": {"$gt": now, "$lte": now + timedelta(days=3)},
        "reminder_sent_3d": False,
    }):
        claimed = await db.users.update_one(
            {
                "_id": user["_id"],
                "reminder_sent_3d": False,
                "plan_expires_at": user["plan_expires_at"],
                "plan_tier": user["plan_tier"],
            },
            {"$set": {"reminder_sent_3d": True, "updated_at": now}},
        )
        if not claimed.modified_count:
            continue
        try:
            result = await telegram_bot_service.send_message(
                user["telegram_id"],
                "⏰ <b>Your Automata pass expires within 3 days</b>\n\n"
                f"Pass expiry: <b>{user['plan_expires_at'].strftime('%B %d, %Y at %H:%M UTC')}</b>.\n"
                "Renew now to keep your channels and schedules running.",
                reply_markup=_billing_button(),
            )
            if result.get("ok"):
                continue
            logger.error("Pass expiry reminder failed for user %s: %s", user["telegram_id"], result)
        except Exception:
            logger.exception("Could not send pass expiry reminder to user %s", user["telegram_id"])
        await db.users.update_one(
            {"_id": user["_id"], "plan_expires_at": user["plan_expires_at"]},
            {"$set": {"reminder_sent_3d": False, "updated_at": datetime.now(timezone.utc)}},
        )
