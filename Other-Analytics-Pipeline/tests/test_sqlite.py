from datetime import UTC, datetime
from decimal import Decimal
from tempfile import TemporaryDirectory
from unittest import TestCase

from tenant_analytics.domain.models import DailyMetric
from tenant_analytics.infrastructure.sqlite import SQLiteRepository


class SQLiteTests(TestCase):
    def test_upserts_and_persists_checkpoint(self) -> None:
        with TemporaryDirectory() as directory:
            repository = SQLiteRepository(f"{directory}/test.db")
            repository.upsert([DailyMetric("a", "2026-01-01", "sale", 1, Decimal("2.5"))])
            repository.upsert([DailyMetric("a", "2026-01-01", "sale", 2, Decimal("5"))])
            watermark = datetime(2026, 1, 2, tzinfo=UTC)
            repository.save("daily", watermark)
            self.assertEqual(repository.metrics(), [DailyMetric("a", "2026-01-01", "sale", 2, Decimal("5"))])
            self.assertEqual(repository.get("daily"), watermark)
