from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest import TestCase

from tenant_analytics.application.pipeline import Pipeline
from tenant_analytics.domain.models import AnalyticsEvent, Tenant
from tenant_analytics.infrastructure.memory import (
    MemoryCatalog, MemoryCheckpointStore, MemoryEventSource, MemoryMetricStore,
)


def build_pipeline(events: tuple[AnalyticsEvent, ...]) -> tuple[Pipeline, MemoryMetricStore]:
    metrics = MemoryMetricStore()
    return Pipeline(
        name="activity",
        catalog=MemoryCatalog((Tenant("active", "source"), Tenant("off", "x", False))),
        source=MemoryEventSource(events), store=metrics,
        checkpoints=MemoryCheckpointStore(), lookback=timedelta(days=2)), metrics


class PipelineTests(TestCase):
    def test_pipeline_filters_window_and_inactive_tenant(self) -> None:
        end = datetime(2026, 2, 10, tzinfo=UTC)
        events = (AnalyticsEvent("ok", "active", end - timedelta(hours=1), "sale", Decimal("7")),
                  AnalyticsEvent("old", "active", end - timedelta(days=3), "sale", Decimal("99")),
                  AnalyticsEvent("off", "off", end - timedelta(hours=1), "sale", Decimal("99")))
        pipeline, metrics = build_pipeline(events)
        result = pipeline.run(until=end)
        self.assertEqual((result.tenant_count, result.extracted_events, result.written_metrics), (1, 1, 1))
        self.assertEqual(next(iter(metrics.rows.values())).total_value, Decimal("7"))

    def test_pipeline_is_idempotent_for_same_window(self) -> None:
        end = datetime(2026, 2, 10, tzinfo=UTC)
        pipeline, metrics = build_pipeline((
            AnalyticsEvent("ok", "active", end - timedelta(hours=1), "sale", Decimal("7")),))
        pipeline.run(until=end)
        pipeline.run(until=end)
        self.assertEqual(len(metrics.rows), 1)

    def test_naive_until_is_rejected(self) -> None:
        pipeline, _ = build_pipeline(())
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            pipeline.run(until=datetime(2026, 1, 1))
