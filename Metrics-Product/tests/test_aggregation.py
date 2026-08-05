from datetime import UTC, datetime
from decimal import Decimal

from metricforge.domain.aggregation import aggregate_daily
from metricforge.domain.models import ActivityEvent, EventKind, MetricName


def event(event_id: str, kind: EventKind, amount: str = "0", user_id: str | None = None):
    return ActivityEvent(
        event_id=event_id,
        tenant_id="tenant-a",
        occurred_at=datetime(2026, 1, 15, 10, tzinfo=UTC),
        kind=kind,
        amount=Decimal(amount),
        user_id=user_id,
    )


def test_aggregate_builds_financial_and_engagement_metrics() -> None:
    points = aggregate_daily(
        [
            event("1", EventKind.ORDER_COMPLETED, "100"),
            event("2", EventKind.ORDER_COMPLETED, "50"),
            event("3", EventKind.ORDER_REFUNDED, "20"),
            event("4", EventKind.USER_ACTIVE, user_id="user-1"),
            event("5", EventKind.USER_ACTIVE, user_id="user-1"),
        ],
        "run-1",
    )
    values = {point.metric_name: point.value for point in points}
    assert values[MetricName.GROSS_REVENUE] == Decimal("150")
    assert values[MetricName.NET_REVENUE] == Decimal("130")
    assert values[MetricName.COMPLETED_ORDERS] == Decimal("2")
    assert values[MetricName.ACTIVE_USERS] == Decimal("1")
    assert values[MetricName.AVERAGE_ORDER_VALUE] == Decimal("75")


def test_average_order_value_is_zero_without_orders() -> None:
    points = aggregate_daily(
        [event("1", EventKind.USER_ACTIVE, user_id="user-1")], "run-1"
    )
    values = {point.metric_name: point.value for point in points}
    assert values[MetricName.AVERAGE_ORDER_VALUE] == Decimal("0")

