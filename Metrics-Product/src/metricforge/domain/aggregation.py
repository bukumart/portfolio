from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import date
from decimal import Decimal

from metricforge.domain.models import ActivityEvent, EventKind, MetricName, MetricPoint


def aggregate_daily(events: Iterable[ActivityEvent], run_id: str) -> list[MetricPoint]:
    """Build deterministic daily tenant metrics from canonical events."""
    revenue: dict[tuple[str, date], Decimal] = defaultdict(Decimal)
    refunds: dict[tuple[str, date], Decimal] = defaultdict(Decimal)
    orders: dict[tuple[str, date], int] = defaultdict(int)
    users: dict[tuple[str, date], set[str]] = defaultdict(set)
    keys: set[tuple[str, date]] = set()

    for event in events:
        key = (event.tenant_id, event.occurred_at.date())
        keys.add(key)
        if event.kind == EventKind.ORDER_COMPLETED:
            revenue[key] += event.amount
            orders[key] += 1
        elif event.kind == EventKind.ORDER_REFUNDED:
            refunds[key] += event.amount
        elif event.kind == EventKind.USER_ACTIVE and event.user_id:
            users[key].add(event.user_id)

    points: list[MetricPoint] = []
    for tenant_id, metric_date in sorted(keys):
        gross = revenue[(tenant_id, metric_date)]
        refund = refunds[(tenant_id, metric_date)]
        order_count = orders[(tenant_id, metric_date)]
        values = {
            MetricName.GROSS_REVENUE: gross,
            MetricName.REFUND_AMOUNT: refund,
            MetricName.NET_REVENUE: gross - refund,
            MetricName.COMPLETED_ORDERS: Decimal(order_count),
            MetricName.ACTIVE_USERS: Decimal(len(users[(tenant_id, metric_date)])),
            MetricName.AVERAGE_ORDER_VALUE: (
                gross / Decimal(order_count) if order_count else Decimal("0")
            ),
        }
        points.extend(
            MetricPoint(tenant_id, metric_date, name, value, run_id)
            for name, value in values.items()
        )
    return points
