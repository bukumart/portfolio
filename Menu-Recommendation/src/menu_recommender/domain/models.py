"""Immutable domain models independent of storage and orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum


class Audience(StrEnum):
    LOCATION = "location"
    CUSTOMER = "customer"


@dataclass(frozen=True, slots=True)
class PurchaseEvent:
    tenant_id: str
    order_id: str
    occurred_at: datetime
    location_id: str
    item_id: str
    quantity: int
    net_amount: Decimal
    customer_key: str | None = None

    def __post_init__(self) -> None:
        if self.occurred_at.tzinfo is None:
            raise ValueError("occurred_at must be timezone-aware")
        if self.quantity <= 0:
            raise ValueError("quantity must be positive")
        if self.net_amount < 0:
            raise ValueError("net_amount cannot be negative")
        for name in ("tenant_id", "order_id", "location_id", "item_id"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} cannot be blank")


@dataclass(frozen=True, slots=True)
class Recommendation:
    tenant_id: str
    audience: Audience
    subject_id: str
    item_id: str
    rank: int
    score: float
    generated_at: datetime
    model_version: str

    def __post_init__(self) -> None:
        if self.rank < 1:
            raise ValueError("rank must be positive")
        if not 0 <= self.score <= 1:
            raise ValueError("score must be between zero and one")
        if self.generated_at.tzinfo is None:
            raise ValueError("generated_at must be timezone-aware")


def utc_now() -> datetime:
    return datetime.now(UTC)
