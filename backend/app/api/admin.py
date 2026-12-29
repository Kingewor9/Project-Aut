"""Admin API router — platform metrics and user broadcasts."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import require_admin
from app.models.user import UserModel
from app.schemas.admin import AdminStatsResponse, BroadcastRequest, BroadcastResponse
from app.services import admin_service

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/stats", response_model=AdminStatsResponse)
async def get_admin_stats(
    _admin_user: UserModel = Depends(require_admin),
):
    """Return platform-wide admin metrics and recent broadcasts."""
    return await admin_service.get_dashboard_stats()


@router.post("/broadcast", response_model=BroadcastResponse)
async def send_admin_broadcast(
    body: BroadcastRequest,
    admin_user: UserModel = Depends(require_admin),
):
    """Broadcast a message via Telegram Bot to all users or a specific subscription tier."""
    message = body.message.strip()
    if not message:
        raise HTTPException(status_code=422, detail="Broadcast message cannot be empty")
    if len(message) > 4096:
        raise HTTPException(status_code=422, detail="Broadcast message must be 4096 characters or fewer")
    return await admin_service.send_broadcast(admin_user, message, body.target_tier)
