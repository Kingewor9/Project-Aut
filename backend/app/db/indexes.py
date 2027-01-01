"""
Create MongoDB indexes on startup to ensure query performance and uniqueness.
"""
from __future__ import annotations

import logging

from pymongo import ASCENDING, DESCENDING, IndexModel

from app.db.mongo import get_db

logger = logging.getLogger(__name__)


async def create_indexes() -> None:
    db = get_db()

    # ── users ──────────────────────────────────────────────────────────────
    await db.users.create_indexes([
        IndexModel([("telegram_id", ASCENDING)], unique=True),
        IndexModel([("username", ASCENDING)]),
    ])
    await db.users.update_many(
        {"plan_tier": {"$exists": False}},
        {"$set": {
            "plan_tier": "free",
            "plan_expires_at": None,
            "reminder_sent_3d": False,
            "last_tx_ref": None,
            "free_test_posts_used": 0,
        }},
    )

    # ── channels ───────────────────────────────────────────────────────────
    await db.channels.create_indexes([
        IndexModel([("user_id", ASCENDING)]),
        IndexModel([("telegram_channel_id", ASCENDING)]),
        IndexModel([("user_id", ASCENDING), ("telegram_channel_id", ASCENDING)], unique=True),
    ])

    # ── subscriptions ──────────────────────────────────────────────────────
    await db.subscriptions.create_indexes([
        IndexModel([("user_id", ASCENDING)], unique=True),
        IndexModel([("plan_id", ASCENDING)]),
    ])

    await db.transactions.create_indexes([
        IndexModel([("tx_ref", ASCENDING)], unique=True),
        IndexModel([("checkout_id", ASCENDING)], unique=True, sparse=True),
        IndexModel([("telegram_id", ASCENDING), ("created_at", DESCENDING)]),
        IndexModel([("status", ASCENDING), ("created_at", ASCENDING)]),
    ])

    # ── usage ──────────────────────────────────────────────────────────────
    await db.usage.create_indexes([
        IndexModel([("channel_id", ASCENDING), ("month_key", ASCENDING)], unique=True),
        IndexModel([("user_id", ASCENDING)]),
    ])

    # Generation feedback is tenant-scoped for later AI/style improvements.
    await db.generation_feedback.create_indexes([
        IndexModel([("channel_id", ASCENDING), ("created_at", DESCENDING)]),
        IndexModel([("user_id", ASCENDING)]),
    ])

    # Scheduled slots are unique so multiple scheduler workers cannot create
    # duplicate daily posts for the same channel and posting time.
    await db.scheduled_posts.create_indexes([
        IndexModel([("channel_id", ASCENDING), ("scheduled_for", ASCENDING)], unique=True),
        IndexModel([("user_id", ASCENDING), ("status", ASCENDING), ("scheduled_for", ASCENDING)]),
        IndexModel([("status", ASCENDING), ("created_at", DESCENDING)]),
    ])

    await db.test_generations.create_indexes([
        IndexModel([("created_at", DESCENDING)]),
    ])

    await db.admin_broadcasts.create_indexes([
        IndexModel([("created_at", DESCENDING)]),
    ])

    logger.info("MongoDB indexes created/verified.")
