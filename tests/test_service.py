
"""Cycle 3: Tests for PaymentService, monkeypatching, and external isolation.

Lead Test Engineer: Student C
Lead Implementation Engineer: Student A
"""

import pytest
import requests

from campuspay.exceptions import (
    InsufficientFundsError,
    MissingApiKeyError,
    NotificationFailedError,
)
from campuspay.service import PaymentService


class DummyResponse:
    def __init__(self, status_code: int = 200, json_data: dict = None):
        self.status_code = status_code
        self._json_data = json_data or {"status": "ok"}

    def json(self):
        return self._json_data


def test_notification_missing_api_key_raises(monkeypatch, empty_repo):
    """Missing API key must raise MissingApiKeyError."""
    monkeypatch.delenv("CAMPUSPAY_API_KEY", raising=False)

    def unexpected_post(*args, **kwargs):
        raise AssertionError("HTTP request must not be sent without an API key")

    monkeypatch.setattr(requests, "post", unexpected_post)

    service = PaymentService(empty_repo)

    with pytest.raises(MissingApiKeyError):
        service.send_payment_notification("alice.epita", 1000, "Coffee")


def test_notification_success_mocked(monkeypatch, empty_repo):
    """A mocked HTTP 200 response must produce a successful notification."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_secret_key_123")

    def fake_post(url, headers, json, timeout):
        assert headers["Authorization"] == "Bearer test_secret_key_123"
        assert json["student_id"] == "alice.epita"
        assert json["amount_cents"] == 1500
        assert json["message"] == "Cafeteria lunch"
        assert timeout == 5.0
        return DummyResponse(status_code=200)

    monkeypatch.setattr(requests, "post", fake_post)

    service = PaymentService(empty_repo)
    result = service.send_payment_notification(
        "alice.epita", 1500, "Cafeteria lunch"
    )

    assert result is True


def test_notification_network_failure_handled(monkeypatch, empty_repo):
    """A network failure must be wrapped in NotificationFailedError."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_key")

    def fake_failing_post(*args, **kwargs):
        raise requests.exceptions.ConnectionError(
            "DNS failure: host unreachable"
        )

    monkeypatch.setattr(requests, "post", fake_failing_post)

    service = PaymentService(empty_repo)

    with pytest.raises(
        NotificationFailedError,
        match="Failed to reach notification gateway",
    ) as exc_info:
        service.send_payment_notification(
            "alice.epita", 1500, "Cafeteria lunch"
        )

    assert isinstance(
        exc_info.value.__cause__,
        requests.exceptions.ConnectionError,
    )
    assert "host unreachable" in str(exc_info.value.__cause__)


def test_notification_http_500_raises(monkeypatch, empty_repo):
    """An HTTP 500 response must raise NotificationFailedError."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_key")

    monkeypatch.setattr(
        requests,
        "post",
        lambda *args, **kwargs: DummyResponse(status_code=500),
    )

    service = PaymentService(empty_repo)

    with pytest.raises(NotificationFailedError, match="500"):
        service.send_payment_notification("alice.epita", 500, "Coffee")


def test_pay_with_discount_success(monkeypatch, funded_repo):
    """Alice receives a 20% discount and the notification is triggered."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_key")

    notification_calls = []

    def fake_post(url, headers, json, timeout):
        notification_calls.append(json)
        return DummyResponse(status_code=200)

    monkeypatch.setattr(requests, "post", fake_post)

    service = PaymentService(funded_repo)

    charged = service.pay_with_discount(
        "alice.epita", 1000, "Algorithms Book"
    )

    assert charged == 800
    assert funded_repo.get_wallet("alice.epita").balance_cents == 4200

    assert len(notification_calls) == 1
    assert notification_calls[0]["student_id"] == "alice.epita"
    assert notification_calls[0]["amount_cents"] == 800


def test_pay_with_discount_insufficient_funds_raises(
    monkeypatch, funded_repo
):
    """Bob must retain his balance when he cannot afford a purchase."""
    monkeypatch.setenv("CAMPUSPAY_API_KEY", "test_key")

    def unexpected_post(*args, **kwargs):
        raise AssertionError(
            "Notification must not be sent for a failed payment"
        )

    monkeypatch.setattr(requests, "post", unexpected_post)

    service = PaymentService(funded_repo)

    with pytest.raises(InsufficientFundsError):
        service.pay_with_discount(
            "bob.epita", 5000, "Computer monitor"
        )

    assert funded_repo.get_wallet("bob.epita").balance_cents == 2000
