from datetime import date, timedelta
from decimal import Decimal

from mrp_planner.application.forecasting import ForecastService
from mrp_planner.config import PlanningConfig
from mrp_planner.domain.models import ItemKey, Sale


def test_weekday_pattern_is_selected_with_chronological_validation() -> None:
    as_of = date(2026, 7, 31)
    key = ItemKey("org-1", "store-1", "meal-1")
    sales = [
        Sale(key, as_of - timedelta(days=offset), Decimal("20") if offset % 7 == 0 else Decimal("2"))
        for offset in range(84)
    ]

    forecasts = ForecastService(PlanningConfig(horizon_days=7)).forecast(sales, as_of)

    assert len(forecasts) == 7
    assert {row.method for row in forecasts} == {"weekday_mean"}
    assert all(row.quantity >= 0 for row in forecasts)
    assert all(row.validation_mae is not None for row in forecasts)


def test_sparse_history_uses_safe_fallback() -> None:
    as_of = date(2026, 7, 31)
    key = ItemKey("org-1", "store-1", "meal-1")
    sales = [Sale(key, as_of, Decimal("5"))]

    result = ForecastService(PlanningConfig(horizon_days=1)).forecast(sales, as_of)

    assert result[0].method == "recent_mean"
    assert result[0].validation_mae is None
    assert result[0].quantity >= 0


def test_future_sales_are_not_used() -> None:
    as_of = date(2026, 7, 31)
    key = ItemKey("org-1", "store-1", "meal-1")
    sales = [
        Sale(key, as_of, Decimal("1")),
        Sale(key, as_of + timedelta(days=1), Decimal("999")),
    ]

    result = ForecastService(PlanningConfig(horizon_days=1)).forecast(sales, as_of)

    assert result[0].quantity < Decimal("100")

