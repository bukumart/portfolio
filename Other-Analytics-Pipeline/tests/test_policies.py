from datetime import UTC, datetime
from decimal import Decimal
from unittest import TestCase

from tenant_analytics.domain.models import AnalyticsEvent, Tenant
from tenant_analytics.domain.policies import aggregate_daily, select_eligible_tenants


class PolicyTests(TestCase):
    def test_selects_only_active_tenants_in_stable_order(self) -> None:
        tenants = [Tenant("z", "two"), Tenant("a", "one"), Tenant("x", "three", False)]
        self.assertEqual([item.tenant_id for item in select_eligible_tenants(tenants)], ["a", "z"])

    def test_duplicate_active_tenant_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "duplicate tenant_id"):
            select_eligible_tenants([Tenant("a", "one"), Tenant("a", "two")])

    def test_daily_aggregation_deduplicates_events_per_tenant(self) -> None:
        timestamp = datetime(2026, 1, 2, 3, tzinfo=UTC)
        events = [AnalyticsEvent("1", "a", timestamp, "order", Decimal("4.50")),
                  AnalyticsEvent("1", "a", timestamp, "order", Decimal("4.50")),
                  AnalyticsEvent("2", "a", timestamp, "order", Decimal("5.50"))]
        metric = aggregate_daily(events)[0]
        self.assertEqual(metric.event_count, 2)
        self.assertEqual(metric.total_value, Decimal("10.00"))

    def test_naive_event_timestamp_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            AnalyticsEvent("1", "a", datetime(2026, 1, 1), "order")
