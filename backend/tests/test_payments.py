import hashlib
import hmac

import pytest

from app.services.payment_service import expected_amount, verify_webhook_signature


@pytest.mark.parametrize(
    ("tier", "duration", "amount"),
    [
        ("starter", 30, 15000),
        ("starter", 90, 40000),
        ("pro", 30, 35000),
        ("pro", 90, 95000),
        ("agency", 30, 70000),
        ("agency", 90, 190000),
    ],
)
def test_expected_ngn_price(tier, duration, amount):
    assert expected_amount(tier, duration) == amount


@pytest.mark.parametrize(("tier", "duration"), [("free", 30), ("starter", 60)])
def test_expected_ngn_price_rejects_invalid_plan_or_duration(tier, duration):
    with pytest.raises(ValueError):
        expected_amount(tier, duration)


def test_bachs_signature_supports_rotating_v1_signatures(monkeypatch):
    body = b'{"type":"collection.succeeded"}'
    timestamp = "1800000000"
    secret = "webhook-secret"
    monkeypatch.setattr("time.time", lambda: 1800000000)
    signature = hmac.new(
        secret.encode(),
        timestamp.encode() + b"." + body,
        hashlib.sha256,
    ).hexdigest()

    assert verify_webhook_signature(
        body, timestamp, f"t={timestamp},v1=old-signature,v1={signature}", secret
    )
    assert not verify_webhook_signature(body, timestamp, "v1=invalid", secret)


def test_bachs_signature_rejects_stale_delivery(monkeypatch):
    monkeypatch.setattr("time.time", lambda: 1800000400)

    assert not verify_webhook_signature(b"{}", "1800000000", "v1=signature", "secret")
