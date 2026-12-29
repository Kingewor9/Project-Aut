"""Admin analytics and broadcast service."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from app.config.plans import DEFAULT_PLAN_ID, PLANS
from app.config.settings import settings
from app.db.mongo import get_db
from app.models.user import UserModel
from app.schemas.admin import AdminStatsResponse, BroadcastResponse, BroadcastSummary, TierCounts
from app.services import telegram_bot_service

logger = logging.getLogger(__name__)

GENERATED_POST_STATUSES = ["pending", "publishing", "published", "rejected"]


async def _resolve_users_with_tiers() -> tuple[list[dict[str, Any]], TierCounts]:
    """Compute each user's effective subscription tier consistently with subscription_service."""
    db = get_db()
    subs_by_user: dict[str, dict[str, Any]] = {}
    async for sub in db.subscriptions.find(
        {}, {"user_id": 1, "plan_id": 1, "status": 1, "stars_invoice_id": 1}
    ):
        subs_by_user[str(sub["user_id"])] = sub

    plan_access = settings.telegram_plan_access
    counts = {"free": 0, "starter": 0, "pro": 0, "agency": 0}
    users_with_tiers: list[dict[str, Any]] = []

    async for user in db.users.find({}, {"_id": 1, "telegram_id": 1}):
        user_id = str(user["_id"])
        telegram_id = user.get("telegram_id")
        sub = subs_by_user.get(user_id)

        tier = DEFAULT_PLAN_ID
        if sub and sub.get("status", "active") == "active" and sub.get("plan_id") in PLANS:
            tier = sub["plan_id"]

        configured_plan = plan_access.get(telegram_id) if telegram_id is not None else None
        if configured_plan in PLANS and not (sub and sub.get("stars_invoice_id")):
            tier = configured_plan

        counts[tier] += 1
        users_with_tiers.append({"user_id": user_id, "telegram_id": telegram_id, "tier": tier})

    return users_with_tiers, TierCounts(**counts)


async def get_dashboard_stats(now: datetime | None = None) -> AdminStatsResponse:
    """Aggregate platform-wide user, channel, tier, content generation, and broadcast stats."""
    current_time = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    today_start = current_time.replace(hour=0, minute=0, second=0, microsecond=0)
    db = get_db()

    users_with_tiers, tier_counts = await _resolve_users_with_tiers()
    total_users = len(users_with_tiers)

    total_channels = await db.channels.count_documents({})
    active_channels = await db.channels.count_documents({
        "is_active": True,
        "automation_status": "active",
    })

    scheduled_total = await db.scheduled_posts.count_documents({
        "status": {"$in": GENERATED_POST_STATUSES},
    })
    scheduled_today = await db.scheduled_posts.count_documents({
        "status": {"$in": GENERATED_POST_STATUSES},
        "created_at": {"$gte": today_start},
    })

    test_total = await db.test_generations.count_documents({})
    test_today = await db.test_generations.count_documents({
        "created_at": {"$gte": today_start},
    })

    usage_posts_total = 0
    usage_tests_total = 0
    async for row in db.usage.aggregate([
        {
            "$group": {
                "_id": None,
                "posts_generated": {"$sum": {"$ifNull": ["$posts_generated", 0]}},
                "test_generations": {"$sum": {"$ifNull": ["$test_generations", 0]}},
            }
        }
    ]):
        usage_posts_total = int(row.get("posts_generated") or 0)
        usage_tests_total = int(row.get("test_generations") or 0)

    total_content_generated = max(scheduled_total, usage_posts_total) + max(test_total, usage_tests_total)
    content_generated_today = scheduled_today + test_today

    recent_broadcasts: list[BroadcastSummary] = []
    async for doc in db.admin_broadcasts.find().sort("created_at", -1).limit(10):
        recent_broadcasts.append(BroadcastSummary(
            id=str(doc["_id"]),
            message=doc["message"],
            target_tier=doc.get("target_tier", "all"),
            total_targets=int(doc.get("total_targets", 0)),
            sent_count=int(doc.get("sent_count", 0)),
            failed_count=int(doc.get("failed_count", 0)),
            created_at=doc["created_at"],
        ))

    return AdminStatsResponse(
        total_users=total_users,
        total_channels=total_channels,
        active_channels=active_channels,
        total_content_generated=total_content_generated,
        content_generated_today=content_generated_today,
        tier_counts=tier_counts,
        recent_broadcasts=recent_broadcasts,
    )


async def send_broadcast(
    admin_user: UserModel,
    message: str,
    target_tier: str = "all",
) -> BroadcastResponse:
    """Broadcast a message via the Telegram bot to all or tier-filtered users."""
    cleaned = message.strip()
    if not cleaned:
        raise ValueError("Broadcast message cannot be empty")

    users_with_tiers, _ = await _resolve_users_with_tiers()
    recipients: list[int] = []
    seen_ids: set[int] = set()
    for user in users_with_tiers:
        telegram_id = user.get("telegram_id")
        if telegram_id is None:
            continue
        if target_tier != "all" and user["tier"] != target_tier:
            continue
        tg_id = int(telegram_id)
        if tg_id not in seen_ids:
            seen_ids.add(tg_id)
            recipients.append(tg_id)

    sent_count = 0
    failed_count = 0
    for index, tg_id in enumerate(recipients):
        try:
            result = await telegram_bot_service.send_message(tg_id, cleaned, parse_mode=None)
            if result.get("ok"):
                sent_count += 1
            else:
                failed_count += 1
        except Exception:
            logger.warning("Broadcast delivery failed for telegram_id=%s", tg_id, exc_info=True)
            failed_count += 1
        if index < len(recipients) - 1:
            await asyncio.sleep(0.05)

    now = datetime.now(timezone.utc)
    doc = {
        "admin_user_id": str(admin_user.id),
        "admin_telegram_id": admin_user.telegram_id,
        "message": cleaned,
        "target_tier": target_tier,
        "total_targets": len(recipients),
        "sent_count": sent_count,
        "failed_count": failed_count,
        "created_at": now,
    }
    inserted = await get_db().admin_broadcasts.insert_one(doc)
    return BroadcastResponse(
        id=str(inserted.inserted_id),
        message=cleaned,
        target_tier=target_tier,
        total_targets=len(recipients),
        sent_count=sent_count,
        failed_count=failed_count,
        created_at=now,
    )
