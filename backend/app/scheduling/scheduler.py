"""
Background scheduler for Automata TG.

Uses APScheduler to run periodic tasks:
- Scheduled content generation
- Publishing jobs
- Usage reset (monthly)
"""
from __future__ import annotations

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.services.posting_service import run_due_posts
from app.services.payment_service import (
    process_expired_passes,
    recover_processing_payments,
    send_pass_expiry_reminders,
)

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


async def _daily_generation_job() -> None:
    await run_due_posts()


async def _monthly_usage_summary_job() -> None:
    """Monthly: archive usage snapshots if needed."""
    logger.info("Monthly usage summary job — placeholder")


async def _pass_maintenance_job() -> None:
    await process_expired_passes()
    await send_pass_expiry_reminders()


async def _payment_recovery_job() -> None:
    await recover_processing_payments()


def start_scheduler() -> None:
    scheduler.add_job(
        _daily_generation_job,
        IntervalTrigger(minutes=1),
        id="daily_generation",
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    scheduler.add_job(
        _monthly_usage_summary_job,
        "cron",
        day=1,
        hour=0,
        minute=5,
        id="monthly_usage_summary",
        replace_existing=True,
    )
    scheduler.add_job(
        _pass_maintenance_job,
        IntervalTrigger(hours=1),
        id="pass_maintenance",
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    scheduler.add_job(
        _payment_recovery_job,
        IntervalTrigger(minutes=5),
        id="payment_recovery",
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    scheduler.start()
    logger.info("APScheduler started.")


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown()
        logger.info("APScheduler stopped.")
