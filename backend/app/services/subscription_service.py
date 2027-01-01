"""
Subscription service — read and update user subscription/plan.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from bson import ObjectId

from app.config.plans import get_plan, PLANS, DEFAULT_PLAN_ID, Plan
from app.config.settings import settings
from app.db.mongo import get_db
from app.models.subscription import SubscriptionModel, SubscriptionStatus


async def get_subscription(user_id: str, telegram_id: int | None = None) -> SubscriptionModel:
    """
    Return the user's subscription. Creates a free plan record if none exists.
    """
    db = get_db()
    now = datetime.now(timezone.utc)

    doc = await db.subscriptions.find_one_and_update(
        {"user_id": user_id},
        {
            "$setOnInsert": {
                "user_id": user_id,
                "plan_id": DEFAULT_PLAN_ID,
                "status": SubscriptionStatus.ACTIVE,
                "stars_amount": 0,
                "started_at": now,
                "created_at": now,
                "updated_at": now,
            }
        },
        upsert=True,
        return_document=True,
    )
    users_collection = getattr(db, "users", None)
    user = await users_collection.find_one(
        {"telegram_id": telegram_id}
        if telegram_id is not None
        else {"_id": ObjectId(user_id)}
    ) if users_collection is not None else None
    if user:
        pass_expiry = user.get("plan_expires_at")
        if (
            user.get("plan_tier") in {"starter", "pro", "agency"}
            and pass_expiry is not None
            and pass_expiry > now
        ):
            doc["plan_id"] = user["plan_tier"]
            doc["status"] = SubscriptionStatus.ACTIVE
            doc["expires_at"] = pass_expiry
            doc["renews_at"] = pass_expiry
            return _doc_to_model(doc)

    plan_access = settings.telegram_plan_access
    if plan_access:
        if telegram_id is None:
            user = await db.users.find_one({"_id": ObjectId(user_id)}, {"telegram_id": 1})
            telegram_id = user.get("telegram_id") if user else None
        configured_plan = plan_access.get(telegram_id)
        if configured_plan and not doc.get("stars_invoice_id"):
            doc["plan_id"] = configured_plan
            doc["status"] = SubscriptionStatus.ACTIVE
    return _doc_to_model(doc)


async def get_user_plan(user_id: str) -> Plan:
    db = get_db()
    users_collection = getattr(db, "users", None)
    user = await users_collection.find_one({"_id": ObjectId(user_id)}) if users_collection is not None else None
    now = datetime.now(timezone.utc)
    if user and user.get("plan_tier") in {"starter", "pro", "agency"}:
        expiry = user.get("plan_expires_at")
        if expiry is not None and expiry > now:
            return get_plan(user["plan_tier"])
    sub = await get_subscription(user_id, user.get("telegram_id") if user else None)
    if sub.expires_at is not None and sub.expires_at <= now:
        return get_plan(DEFAULT_PLAN_ID)
    return get_plan(sub.plan_id)


async def change_plan(user_id: str, new_plan_id: str) -> SubscriptionModel:
    """Update user's plan (called after successful Stars payment)."""
    if new_plan_id not in PLANS:
        raise ValueError(f"Unknown plan: {new_plan_id}")
    db = get_db()
    now = datetime.now(timezone.utc)
    doc = await db.subscriptions.find_one_and_update(
        {"user_id": user_id},
        {
            "$set": {
                "plan_id": new_plan_id,
                "status": SubscriptionStatus.ACTIVE,
                "updated_at": now,
            }
        },
        return_document=True,
        upsert=True,
    )
    return _doc_to_model(doc)


async def create_pending_payment(
    user_id: str,
    telegram_id: int,
    plan_id: str,
    payload: str,
) -> None:
    if plan_id not in PLANS or PLANS[plan_id].price_stars <= 0:
        raise ValueError("Only paid plans can be purchased")
    now = datetime.now(timezone.utc)
    await get_db().subscription_payments.update_one(
        {"payload": payload},
        {"$set": {
            "user_id": user_id,
            "telegram_id": telegram_id,
            "plan_id": plan_id,
            "amount": PLANS[plan_id].price_stars,
            "status": "pending",
            "created_at": now,
            "updated_at": now,
        }},
        upsert=True,
    )


async def complete_payment(
    payload: str,
    telegram_id: int,
    charge_id: str,
    amount: int,
) -> bool:
    """Apply one verified Telegram payment exactly once."""
    db = get_db()
    payment = await db.subscription_payments.find_one_and_update(
        {
            "payload": payload,
            "telegram_id": telegram_id,
            "status": "pending",
            "amount": amount,
        },
        {"$set": {
            "status": "paid",
            "telegram_payment_charge_id": charge_id,
            "paid_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }},
        return_document=True,
    )
    if not payment:
        return False

    plan_id = payment["plan_id"]
    now = datetime.now(timezone.utc)
    subscription = await db.subscriptions.find_one({"user_id": payment["user_id"]})
    started_at = subscription.get("started_at", now) if subscription else now
    doc = await db.subscriptions.find_one_and_update(
        {"user_id": payment["user_id"]},
        {"$set": {
            "plan_id": plan_id,
            "status": SubscriptionStatus.ACTIVE,
            "stars_invoice_id": charge_id,
            "stars_amount": amount,
            "started_at": started_at,
            "renews_at": now + timedelta(days=30),
            "expires_at": now + timedelta(days=30),
            "updated_at": now,
        }, "$setOnInsert": {"user_id": payment["user_id"], "created_at": now}},
        upsert=True,
        return_document=True,
    )
    return bool(doc)


async def create_pending_usage_payment(
    user_id: str,
    telegram_id: int,
    channel_id: str,
    usage_type: str,
    payload: str,
    amount: int,
) -> None:
    now = datetime.now(timezone.utc)
    await get_db().usage_payments.update_one(
        {"payload": payload},
        {"$set": {
            "user_id": user_id,
            "telegram_id": telegram_id,
            "channel_id": channel_id,
            "usage_type": usage_type,
            "amount": amount,
            "status": "pending",
            "created_at": now,
            "updated_at": now,
        }},
        upsert=True,
    )


async def complete_usage_payment(
    payload: str,
    telegram_id: int,
    charge_id: str,
    amount: int,
    credits: int,
) -> bool:
    """Verify and apply a one-time onboarding credit purchase exactly once."""
    payment = await get_db().usage_payments.find_one_and_update(
        {
            "payload": payload,
            "telegram_id": telegram_id,
            "status": "pending",
            "amount": amount,
        },
        {"$set": {
            "status": "paid",
            "telegram_payment_charge_id": charge_id,
            "paid_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }},
        return_document=True,
    )
    if not payment:
        return False

    from app.services import usage_service

    bonus_field = {
        "test_generation": "test_generation_bonus",
        "style_analysis": "style_analysis_bonus",
    }.get(payment["usage_type"])
    if not bonus_field:
        return False
    await usage_service.add_onboarding_credits(
        payment["user_id"], payment["channel_id"], bonus_field, credits
    )
    return True


def _doc_to_model(doc: dict) -> SubscriptionModel:
    doc["_id"] = str(doc["_id"])
    return SubscriptionModel(**doc)
