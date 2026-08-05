"""Domain types with no infrastructure dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum


class EventKind(StrEnum):
    SALE = "sale"
    REMOVAL = "removal"
    CANCELLATION = "cancellation"
    VOID = "void"
    NON_SALE = "non_sale"


@dataclass(frozen=True, slots=True)
class TransactionEvent:
    event_id: str
    tenant_id: str
    location_id: str
    occurred_at: datetime
    kind: EventKind
    amount: Decimal
    actor_id: str | None = None
    session_seconds: int | None = None

    def __post_init__(self) -> None:
        if not self.event_id.strip() or not self.tenant_id.strip() or not self.location_id.strip():
            raise ValueError("event, tenant, and location identifiers must be non-empty")
        if self.occurred_at.tzinfo is None or self.occurred_at.utcoffset() is None:
            raise ValueError("occurred_at must be timezone-aware")
        if self.amount < 0:
            raise ValueError("amount must be non-negative; use event kind for semantics")
        if self.session_seconds is not None and self.session_seconds < 0:
            raise ValueError("session_seconds cannot be negative")

    @property
    def normalized_time(self) -> datetime:
        return self.occurred_at.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class DailySignal:
    signal_id: str
    tenant_id: str
    location_id: str
    business_date: str
    gross_sales: Decimal
    removal_amount: Decimal
    cancellation_amount: Decimal
    void_amount: Decimal
    non_sale_amount: Decimal
    exception_ratio: Decimal | None
    median_session_seconds: float | None
    long_session_count: int
    risk_score: int
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ActorSignal:
    signal_id: str
    tenant_id: str
    location_id: str
    business_date: str
    actor_id: str
    removal_amount: Decimal
    removal_count: int
