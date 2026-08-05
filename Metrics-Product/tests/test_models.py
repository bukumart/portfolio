from datetime import UTC, datetime
from decimal import Decimal

import pytest

from metricforge.domain.errors import ContractViolation
from metricforge.domain.models import ActivityEvent, EventKind, RunWindow


def test_window_uses_half_open_interval() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    end = datetime(2026, 1, 2, tzinfo=UTC)
    window = RunWindow(start, end)
    assert window.contains(start)
    assert not window.contains(end)


def test_event_requires_timezone() -> None:
    with pytest.raises(ContractViolation, match="UTC offset"):
        ActivityEvent("id", "tenant", datetime(2026, 1, 1), EventKind.ORDER_COMPLETED)


def test_active_event_requires_user() -> None:
    with pytest.raises(ContractViolation, match="user_id"):
        ActivityEvent(
            "id", "tenant", datetime(2026, 1, 1, tzinfo=UTC), EventKind.USER_ACTIVE
        )


def test_negative_amount_is_rejected() -> None:
    with pytest.raises(ContractViolation, match="non-negative"):
        ActivityEvent(
            "id",
            "tenant",
            datetime(2026, 1, 1, tzinfo=UTC),
            EventKind.ORDER_COMPLETED,
            Decimal("-1"),
        )

