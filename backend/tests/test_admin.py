import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from bson import ObjectId
import pytest
from fastapi import HTTPException

from app.api import admin as admin_api
from app.api import deps
from app.api import users as users_api
from app.config.settings import Settings, settings
from app.core.exceptions import ForbiddenException
from app.models.user import UserModel
from app.schemas.admin import BroadcastRequest
from app.services import admin_service, telegram_bot_service


class FakeCursor:
    def __init__(self, docs):
        self._docs = list(docs)

    def sort(self, field, direction):
        reverse = direction < 0
        self._docs.sort(key=lambda item: item.get(field), reverse=reverse)
        return self

    def limit(self, count):
        self._docs = self._docs[:count]
        return self

    def __aiter__(self):
        self._iter = iter(self._docs)
        return self

    async def __anext__(self):
        try:
            return dict(next(self._iter))
        except StopIteration as exc:
            raise StopAsyncIteration from exc


class FakeCollection:
    def __init__(self, docs=None):
        self.docs = list(docs or [])

    def _matches(self, doc, query):
        for key, value in query.items():
            actual = doc.get(key)
            if isinstance(value, dict):
                if "$in" in value and actual not in value["$in"]:
                    return False
                if "$gte" in value and (actual is None or actual < value["$gte"]):
                    return False
            else:
                if actual != value:
                    return False
        return True

    def find(self, query=None, _projection=None):
        query = query or {}
        return FakeCursor([doc for doc in self.docs if self._matches(doc, query)])

    async def count_documents(self, query):
        return sum(1 for doc in self.docs if self._matches(doc, query))

    async def insert_one(self, doc):
        stored = dict(doc)
        stored.setdefault("_id", ObjectId())
        self.docs.append(stored)
        return SimpleNamespace(inserted_id=stored["_id"])

    def aggregate(self, _pipeline):
        posts_sum = sum(int(doc.get("posts_generated") or 0) for doc in self.docs)
        tests_sum = sum(int(doc.get("test_generations") or 0) for doc in self.docs)
        rows = [{"_id": None, "posts_generated": posts_sum, "test_generations": tests_sum}] if self.docs else []
        return FakeCursor(rows)


class FakeDatabase:
    def __init__(
        self,
        users=None,
        subscriptions=None,
        channels=None,
        scheduled_posts=None,
        test_generations=None,
        usage=None,
        admin_broadcasts=None,
    ):
        self.users = FakeCollection(users)
        self.subscriptions = FakeCollection(subscriptions)
        self.channels = FakeCollection(channels)
        self.scheduled_posts = FakeCollection(scheduled_posts)
        self.test_generations = FakeCollection(test_generations)
        self.usage = FakeCollection(usage)
        self.admin_broadcasts = FakeCollection(admin_broadcasts)


def test_settings_admin_ids_parses_single_and_multiple():
    cfg = Settings(
        _env_file=None,
        admin_telegram_id="1001",
        admin_telegram_ids="1002, 1003,1001",
    )
    assert cfg.admin_ids == {1001, 1002, 1003}


def test_settings_admin_ids_rejects_invalid_values():
    cfg = Settings(_env_file=None, admin_telegram_id="not-a-number")
    with pytest.raises(ValueError, match="ADMIN_TELEGRAM_ID"):
        _ = cfg.admin_ids


def test_require_admin_and_get_me_enforce_admin_telegram_id(monkeypatch):
    monkeypatch.setattr(settings, "admin_telegram_id", "999")
    monkeypatch.setattr(settings, "admin_telegram_ids", "")

    admin_user = UserModel(_id=ObjectId(), telegram_id=999, first_name="Owner")
    regular_user = UserModel(_id=ObjectId(), telegram_id=123, first_name="Member")

    assert asyncio.run(deps.require_admin(admin_user)).telegram_id == 999
    with pytest.raises(ForbiddenException):
        asyncio.run(deps.require_admin(regular_user))

    assert asyncio.run(users_api.get_me(admin_user)).is_admin is True
    assert asyncio.run(users_api.get_me(regular_user)).is_admin is False


def test_admin_stats_aggregates_users_channels_tiers_and_content(monkeypatch):
    now = datetime(2026, 12, 29, 10, 0, tzinfo=timezone.utc)
    yesterday = now - timedelta(days=1)

    u1, u2, u3, u4, u5 = (ObjectId() for _ in range(5))
    users = [
        {"_id": u1, "telegram_id": 101},  # no subscription row -> free
        {"_id": u2, "telegram_id": 102},  # starter via complimentary setting
        {"_id": u3, "telegram_id": 103},  # pro paid
        {"_id": u4, "telegram_id": 104},  # agency paid
        {"_id": u5, "telegram_id": 105},  # expired starter -> falls back to free
    ]
    subscriptions = [
        {"user_id": str(u3), "plan_id": "pro", "status": "active", "stars_invoice_id": "inv-1"},
        {"user_id": str(u4), "plan_id": "agency", "status": "active", "stars_invoice_id": "inv-2"},
        {"user_id": str(u5), "plan_id": "starter", "status": "expired"},
    ]
    channels = [
        {"_id": ObjectId(), "is_active": True, "automation_status": "active"},
        {"_id": ObjectId(), "is_active": True, "automation_status": "paused"},
        {"_id": ObjectId(), "is_active": False, "automation_status": "inactive"},
    ]
    scheduled_posts = [
        {"_id": ObjectId(), "status": "published", "created_at": now - timedelta(hours=2)},
        {"_id": ObjectId(), "status": "pending", "created_at": now - timedelta(hours=1)},
        {"_id": ObjectId(), "status": "rejected", "created_at": yesterday},
        {"_id": ObjectId(), "status": "failed", "created_at": now},
    ]
    test_generations = [
        {"_id": ObjectId(), "created_at": now - timedelta(minutes=30)},
        {"_id": ObjectId(), "created_at": yesterday},
    ]
    usage = [
        {"posts_generated": 5, "test_generations": 3},
    ]

    monkeypatch.setattr(settings, "starter_telegram_ids", "102")
    monkeypatch.setattr(settings, "pro_telegram_ids", "")
    monkeypatch.setattr(settings, "agency_telegram_ids", "")
    fake_db = FakeDatabase(
        users=users,
        subscriptions=subscriptions,
        channels=channels,
        scheduled_posts=scheduled_posts,
        test_generations=test_generations,
        usage=usage,
    )
    monkeypatch.setattr(admin_service, "get_db", lambda: fake_db)

    stats = asyncio.run(admin_service.get_dashboard_stats(now=now))

    assert stats.total_users == 5
    assert stats.total_channels == 3
    assert stats.active_channels == 1
    # max(scheduled_total=3, usage_posts=5) + max(test_total=2, usage_tests=3) = 8
    assert stats.total_content_generated == 8
    # today: 2 scheduled (published + pending) + 1 test = 3
    assert stats.content_generated_today == 3
    assert stats.tier_counts.free == 2
    assert stats.tier_counts.starter == 1
    assert stats.tier_counts.pro == 1
    assert stats.tier_counts.agency == 1


def test_admin_broadcast_sends_to_selected_tier_and_handles_failures(monkeypatch):
    u1, u2, u3 = (ObjectId() for _ in range(3))
    fake_db = FakeDatabase(
        users=[
            {"_id": u1, "telegram_id": 201},
            {"_id": u2, "telegram_id": 202},
            {"_id": u3, "telegram_id": 203},
        ],
        subscriptions=[
            {"user_id": str(u1), "plan_id": "pro", "status": "active"},
            {"user_id": str(u2), "plan_id": "pro", "status": "active"},
            {"user_id": str(u3), "plan_id": "free", "status": "active"},
        ],
    )
    monkeypatch.setattr(settings, "starter_telegram_ids", "")
    monkeypatch.setattr(settings, "pro_telegram_ids", "")
    monkeypatch.setattr(settings, "agency_telegram_ids", "")
    monkeypatch.setattr(admin_service, "get_db", lambda: fake_db)

    sent_calls = []

    async def fake_send_message(chat_id, text, parse_mode=None, **_kwargs):
        sent_calls.append((chat_id, text, parse_mode))
        if chat_id == 202:
            return {"ok": False, "description": "Forbidden: bot was blocked"}
        return {"ok": True}

    monkeypatch.setattr(telegram_bot_service, "send_message", fake_send_message)

    admin_user = UserModel(_id=ObjectId(), telegram_id=999, first_name="Owner")
    result = asyncio.run(
        admin_api.send_admin_broadcast(
            BroadcastRequest(message="  Hello Pro users <update>  ", target_tier="pro"),
            admin_user,
        )
    )

    assert result.target_tier == "pro"
    assert result.total_targets == 2
    assert result.sent_count == 1
    assert result.failed_count == 1
    assert sent_calls == [
        (201, "Hello Pro users <update>", None),
        (202, "Hello Pro users <update>", None),
    ]
    assert len(fake_db.admin_broadcasts.docs) == 1


def test_admin_broadcast_rejects_empty_and_oversized_messages():
    admin_user = UserModel(_id=ObjectId(), telegram_id=999, first_name="Owner")

    with pytest.raises(HTTPException) as blank_err:
        asyncio.run(
            admin_api.send_admin_broadcast(BroadcastRequest(message="   "), admin_user)
        )
    assert blank_err.value.status_code == 422

    with pytest.raises(HTTPException) as long_err:
        asyncio.run(
            admin_api.send_admin_broadcast(BroadcastRequest(message="a" * 4097), admin_user)
        )
    assert long_err.value.status_code == 422
