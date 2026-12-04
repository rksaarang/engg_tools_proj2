
"""Payment orchestration and external notification service layer."""

import os
import requests

from campuspay.exceptions import (
    InsufficientFundsError,
    MissingApiKeyError,
    NotificationFailedError,
)
from campuspay.repository import WalletRepository
from campuspay.wallet import Wallet, calculate_discount


class PaymentService:
    """Service orchestrating payments, discounts, and notifications."""

    DEFAULT_NOTIFICATION_URL = (
        "https://api.campuspay-notifications.internal/v1/notify"
    )

    def __init__(
        self,
        repo: WalletRepository,
        notification_url: str = DEFAULT_NOTIFICATION_URL,
    ) -> None:
        self.repo = repo
        self.notification_url = notification_url

    def send_payment_notification(
        self,
        student_id: str,
        amount_cents: int,
        message: str,
    ) -> bool:
        """Send a payment notification through the external API."""

        api_key = os.getenv("CAMPUSPAY_API_KEY")

        if not api_key:
            raise MissingApiKeyError(
                "CAMPUSPAY_API_KEY not configured"
            )

        headers = {
            "Authorization": f"Bearer {api_key}"
        }

        payload = {
            "student_id": student_id,
            "amount_cents": amount_cents,
            "message": message,
        }

        try:
            response = requests.post(
                self.notification_url,
                headers=headers,
                json=payload,
                timeout=5.0,
            )
        except requests.exceptions.RequestException as err:
            raise NotificationFailedError(
                "Failed to reach notification gateway"
            ) from err

        if response.status_code != 200:
            raise NotificationFailedError(
                f"HTTP error: {response.status_code}"
            )

        return True

    def pay_with_discount(
        self,
        student_id: str,
        amount_cents: int,
        item_name: str,
    ) -> int:
        """Apply discount, deduct wallet balance, and send notification."""

        wallet = self.repo.get_wallet(student_id)

        discount = calculate_discount(
            amount_cents,
            wallet.profile,
        )

        charged_amount = amount_cents - discount

        if wallet.balance_cents < charged_amount:
            raise InsufficientFundsError(
                "Insufficient funds for this payment"
            )

        wallet.balance_cents -= charged_amount

        self.send_payment_notification(
            student_id,
            charged_amount,
            item_name,
        )

        return charged_amount
