from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from types import MappingProxyType

from metricforge.domain.errors import ContractViolation


class EventKind(StrEnum):
    ORDER_COMPLETED = "order_completed"
    ORDER_REFUNDED = "order_refunded"
    USER_ACTIVE = "user_active"


class MetricName(StrEnum):
    GROSS_REVENUE = "gross_revenue"
    REFUND_AMOUNT = "refund_amount"
    NET_REVENUE = "net_revenue"
    COMPLETED_ORDERS = "completed_orders"
    ACTIVE_USERS = "active_users"
    AVERAGE_ORDER_VALUE = "average_order_value"


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ContractViolation("timestamps must include a UTC offset")
    return value.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class RunWindow:
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        start, end = _utc(self.start), _utc(self.end)
        if start >= end:
            raise ContractViolation("window start must be earlier than window end")
        object.__setattr__(self, "start", start)
        object.__setattr__(self, "end", end)

    def contains(self, timestamp: datetime) -> bool:
        return self.start <= _utc(timestamp) < self.end


@dataclass(frozen=True, slots=True)
class ActivityEvent:
    event_id: str
    tenant_id: str
    occurred_at: datetime
    kind: EventKind
    amount: Decimal = Decimal("0")
    user_id: str | None = None
    dimensions: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        event_id, tenant_id = self.event_id.strip(), self.tenant_id.strip()
        if not event_id or not tenant_id:
            raise ContractViolation("event_id and tenant_id are required")
        timestamp = _utc(self.occurred_at)
        amount = Decimal(str(self.amount))
        if amount < 0:
            raise ContractViolation("amount must be non-negative")
        if self.kind == EventKind.USER_ACTIVE and not self.user_id:
            raise ContractViolation("user_active events require user_id")
        clean_dimensions = {
            str(key).strip(): str(value).strip()
            for key, value in self.dimensions.items()
            if str(key).strip() and str(value).strip()
        }
        object.__setattr__(self, "event_id", event_id)
        object.__setattr__(self, "tenant_id", tenant_id)
        object.__setattr__(self, "occurred_at", timestamp)
        object.__setattr__(self, "amount", amount)
        object.__setattr__(self, "dimensions", MappingProxyType(clean_dimensions))


@dataclass(frozen=True, slots=True)
class MetricPoint:
    tenant_id: str
    metric_date: date
    metric_name: MetricName
    value: Decimal
    run_id: str


@dataclass(frozen=True, slots=True)
class PipelineResult:
    run_id: str
    input_rows: int
    unique_rows: int
    duplicate_rows: int
    metrics_written: int

