from datetime import UTC, datetime
from decimal import Decimal
import unittest

from risk_signal.domain import EventKind, TransactionEvent
from risk_signal.engine import aggregate
from risk_signal.policy import RiskPolicy


def event(identifier: str, kind: EventKind, amount: str, **kwargs: object) -> TransactionEvent:
    return TransactionEvent(
        event_id=identifier,
        tenant_id="tenant-a",
        location_id="store-1",
        occurred_at=datetime(2026, 1, 2, 10, tzinfo=UTC),
        kind=kind,
        amount=Decimal(amount),
        **kwargs,
    )


class AggregationTests(unittest.TestCase):
    def test_aggregates_explainable_daily_and_actor_signals(self) -> None:
        rows = [
            event("s1", EventKind.SALE, "1000", session_seconds=100),
            event("s2", EventKind.SALE, "500", session_seconds=8_000),
            event("s3", EventKind.SALE, "0", session_seconds=9_000),
            event("r1", EventKind.REMOVAL, "100", actor_id="user-7"),
            event("v1", EventKind.VOID, "150"),
        ]
        daily, actors = aggregate(rows, RiskPolicy())
        self.assertEqual(len(daily), 1)
        self.assertEqual(daily[0].gross_sales, Decimal("1500"))
        self.assertEqual(daily[0].exception_ratio, Decimal("0.1666666666666666666666666667"))
        self.assertEqual(daily[0].median_session_seconds, 8_000)
        self.assertEqual(daily[0].risk_score, 100)
        self.assertEqual(
            daily[0].reasons, ("critical_exception_ratio", "repeated_long_sessions")
        )
        self.assertEqual(actors[0].actor_id, "user-7")
        self.assertEqual(actors[0].removal_count, 1)

    def test_identical_replays_are_deduplicated(self) -> None:
        row = event("s1", EventKind.SALE, "1000")
        daily, _ = aggregate([row, row], RiskPolicy())
        self.assertEqual(daily[0].gross_sales, Decimal("1000"))

    def test_conflicting_duplicate_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "conflicting duplicate"):
            aggregate(
                [event("same", EventKind.SALE, "100"), event("same", EventKind.SALE, "200")],
                RiskPolicy(),
            )

    def test_low_sales_has_no_ratio_to_avoid_unstable_alerts(self) -> None:
        daily, _ = aggregate(
            [event("s", EventKind.SALE, "50"), event("r", EventKind.REMOVAL, "40")],
            RiskPolicy(),
        )
        self.assertIsNone(daily[0].exception_ratio)
        self.assertEqual(daily[0].risk_score, 0)
