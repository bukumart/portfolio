from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import date, timedelta
from decimal import Decimal
from statistics import fmean

from mrp_planner.config import PlanningConfig
from mrp_planner.domain.models import DemandForecast, ItemKey, Sale

Predictor = Callable[[list[tuple[date, float]], date], float]


def _recent_mean(history: list[tuple[date, float]], _target: date) -> float:
    return fmean(value for _, value in history[-28:]) if history else 0.0


def _weekday_mean(history: list[tuple[date, float]], target: date) -> float:
    matches = [value for day, value in history[-84:] if day.weekday() == target.weekday()]
    return fmean(matches) if matches else _recent_mean(history, target)


class ForecastService:
    """Select a transparent baseline with chronological holdout validation."""

    _candidates: dict[str, Predictor] = {
        "recent_mean": _recent_mean,
        "weekday_mean": _weekday_mean,
    }

    def __init__(self, config: PlanningConfig) -> None:
        self._config = config

    def forecast(self, sales: Iterable[Sale], as_of: date) -> list[DemandForecast]:
        grouped: dict[ItemKey, dict[date, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
        for sale in sales:
            if sale.business_date <= as_of:
                grouped[sale.key][sale.business_date] += sale.quantity

        forecasts: list[DemandForecast] = []
        for key, observations in sorted(grouped.items(), key=lambda pair: repr(pair[0])):
            series = self._daily_series(observations, as_of)
            method, mae = self._select(series)
            predictor = self._candidates[method]
            mutable_history = list(series)
            for offset in range(1, self._config.horizon_days + 1):
                target = as_of + timedelta(days=offset)
                prediction = max(0.0, predictor(mutable_history, target))
                quantity = Decimal(str(round(prediction, 4)))
                forecasts.append(DemandForecast(key, target, quantity, method, mae))
                mutable_history.append((target, prediction))
        return forecasts

    def _daily_series(
        self, observations: dict[date, Decimal], as_of: date
    ) -> list[tuple[date, float]]:
        lower_bound = as_of - timedelta(days=self._config.lookback_days - 1)
        if self._config.missing_sales_as_zero:
            return [
                (day := lower_bound + timedelta(days=offset), float(observations.get(day, 0)))
                for offset in range(self._config.lookback_days)
            ]
        return [
            (day, float(quantity))
            for day, quantity in sorted(observations.items())
            if lower_bound <= day <= as_of
        ]

    def _select(self, series: list[tuple[date, float]]) -> tuple[str, Decimal | None]:
        observed = sum(value > 0 for _, value in series)
        validation_size = min(self._config.validation_days, max(0, len(series) // 3))
        split = len(series) - validation_size
        if observed < self._config.minimum_history_days or validation_size == 0:
            return "recent_mean", None

        scores: dict[str, float] = {}
        for name, predictor in self._candidates.items():
            errors: list[float] = []
            for index in range(split, len(series)):
                errors.append(abs(series[index][1] - predictor(series[:index], series[index][0])))
            scores[name] = fmean(errors)
        winner = min(scores, key=lambda name: (scores[name], name))
        return winner, Decimal(str(round(scores[winner], 4)))

