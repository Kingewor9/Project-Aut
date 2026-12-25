import asyncio

from bson import ObjectId
import pytest

from app.config.settings import Settings, settings
from app.services import subscription_service


class FakeSubscriptions:
    def __init__(self, document):
        self.document = document

    async def find_one_and_update(self, *args, **kwargs):
        return dict(self.document)


class FakeDatabase:
    def __init__(self, subscription):
        self.subscriptions = FakeSubscriptions(subscription)


def test_telegram_plan_access_parses_comma_separated_ids():
    settings = Settings(
        _env_file=None,
        starter_telegram_ids="123, 456",
        pro_telegram_ids="789",
        agency_telegram_ids="",
    )

    assert settings.telegram_plan_access == {
        123: "starter",
        456: "starter",
        789: "pro",
    }


@pytest.mark.parametrize(
    ("values", "error"),
    [
        ({"starter_telegram_ids": "123,not-an-id"}, "Invalid Telegram user ID"),
        (
            {"starter_telegram_ids": "123", "pro_telegram_ids": "123"},
            "configured for multiple plans",
        ),
    ],
)
def test_telegram_plan_access_rejects_invalid_or_ambiguous_ids(values, error):
    settings = Settings(_env_file=None, **values)

    with pytest.raises(ValueError, match=error):
        _ = settings.telegram_plan_access


@pytest.mark.parametrize(
    ("subscription", "expected_plan"),
    [
        ({"plan_id": "free"}, "starter"),
        ({"plan_id": "pro", "stars_invoice_id": "paid-charge"}, "pro"),
    ],
)
def test_configured_plan_access_preserves_paid_upgrades(monkeypatch, subscription, expected_plan):
    document = {
        "_id": ObjectId(),
        "user_id": "user-1",
        "status": "active",
        "stars_amount": 0,
        **subscription,
    }
    monkeypatch.setattr(settings, "starter_telegram_ids", "123")
    monkeypatch.setattr(settings, "pro_telegram_ids", "")
    monkeypatch.setattr(settings, "agency_telegram_ids", "")
    monkeypatch.setattr(subscription_service, "get_db", lambda: FakeDatabase(document))

    result = asyncio.run(subscription_service.get_subscription("user-1", telegram_id=123))

    assert result.plan_id == expected_plan
    assert document["plan_id"] == subscription["plan_id"]
