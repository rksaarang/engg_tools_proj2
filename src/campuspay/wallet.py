
"""Wallet data models and student discount logic."""

from dataclasses import dataclass
from typing import Literal

from campuspay.exceptions import InvalidProfileError, NegativeBalanceError

VALID_PROFILES = ("standard", "boursier")


@dataclass
class Wallet:
    """Represents a student CampusPay wallet account."""

    student_id: str
    balance_cents: int
    profile: str = "standard"

    def __post_init__(self) -> None:
        """Validate wallet data after initialization."""

        if self.balance_cents < 0:
            raise NegativeBalanceError("Balance cannot be negative")

        if self.profile not in VALID_PROFILES:
            raise InvalidProfileError("Invalid student profile")


def calculate_discount(amount_cents: int, profile: str) -> int:
    """Calculate student discount in euro cents."""

    if amount_cents < 0:
        raise ValueError("Amount cannot be negative")

    if profile not in VALID_PROFILES:
        raise InvalidProfileError("Invalid student profile")

    if profile == "boursier":
        return round(amount_cents * 0.20)

    return 0
