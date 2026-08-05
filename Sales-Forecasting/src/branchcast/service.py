"""Forecasting application service and pipeline orchestration."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Callable, Sequence

from .config import Settings
from .domain import DailyValue, Forecast, ModelMetric, NegativeForecastPolicy, Rejection, SalesObservation
from .models import LinearTrend, ModelStrategy, SeasonalNaive, WeekdayMean
from .ports import ForecastPublisher, SalesSource


@dataclass(frozen=True, slots=True)
class RunSummary:
    run_id: str
    input_rows: int
    forecast_rows: int
    evaluated_models: int
    rejected_series: int


class ForecastingService:
    def __init__(self, settings: Settings, strategies: Sequence[ModelStrategy] | None = None) -> None:
        self.settings = settings
        self.strategies = tuple(strategies or (
            SeasonalNaive(settings.season_length_days), WeekdayMean(), LinearTrend()
        ))

    def forecast(
        self, observations: Sequence[SalesObservation], as_of: date | None = None
    ) -> tuple[list[Forecast], list[ModelMetric], list[Rejection]]:
        grouped: dict[tuple[str, str], list[SalesObservation]] = defaultdict(list)
        for item in observations:
            grouped[(item.tenant_id, item.branch_id)].append(item)
        cutoff = as_of or max(item.sales_date for item in observations)
        forecasts: list[Forecast] = []
        metrics: list[ModelMetric] = []
        rejections: list[Rejection] = []
        for (tenant, branch), records in sorted(grouped.items()):
            usable = [item for item in records if item.sales_date <= cutoff]
            result = self._prepare(usable, cutoff)
            if isinstance(result, str):
                rejections.append(Rejection(tenant, branch, result))
                continue
            train, validation = result[:-self.settings.validation_days], result[-self.settings.validation_days :]
            scored: list[tuple[float, float, ModelStrategy]] = []
            validation_days = [item.day for item in validation]
            actual = [item.value for item in validation]
            for strategy in self.strategies:
                predicted = strategy.fit(train).predict(validation_days)
                mae = sum(abs(a - p) for a, p in zip(actual, predicted)) / len(actual)
                smape = self._smape(actual, predicted)
                scored.append((mae, smape, strategy))
            selected = min(scored, key=lambda item: (item[0], item[1], item[2].name))[2]
            for mae, smape, strategy in scored:
                metrics.append(ModelMetric(tenant, branch, strategy.name, mae, smape, len(validation), strategy is selected))
            future_days = [cutoff + timedelta(days=offset) for offset in range(1, self.settings.forecast_horizon_days + 1)]
            values = selected.fit(result).predict(future_days)
            for day, value in zip(future_days, values):
                if self.settings.negative_forecast_policy is NegativeForecastPolicy.FLOOR_ZERO:
                    value = max(0.0, value)
                forecasts.append(Forecast(tenant, branch, day, round(value, 4), selected.name, cutoff))
        return forecasts, metrics, rejections

    def _prepare(self, records: Sequence[SalesObservation], cutoff: date) -> list[DailyValue] | str:
        if not records:
            return "no observations on or before cutoff"
        by_day = {item.sales_date: item.net_sales for item in records}
        first = min(by_day)
        history_days = (cutoff - first).days + 1
        if history_days < self.settings.minimum_history_days:
            return f"history_too_short:{history_days}<{self.settings.minimum_history_days}"
        if len(by_day) < self.settings.minimum_observed_days:
            return f"observations_too_sparse:{len(by_day)}<{self.settings.minimum_observed_days}"
        last_active = max((day for day, value in by_day.items() if value != 0), default=first)
        inactivity = (cutoff - last_active).days
        if inactivity >= self.settings.activity_window_days:
            return f"inactive:{inactivity}_days"
        return [DailyValue(first + timedelta(days=i), by_day.get(first + timedelta(days=i), 0.0)) for i in range(history_days)]

    @staticmethod
    def _smape(actual: Sequence[float], predicted: Sequence[float]) -> float:
        parts = []
        for observed, estimate in zip(actual, predicted):
            denominator = abs(observed) + abs(estimate)
            parts.append(0.0 if denominator == 0 else 2 * abs(estimate - observed) / denominator)
        return 100 * sum(parts) / len(parts)


class Pipeline:
    def __init__(
        self,
        source: SalesSource,
        publisher: ForecastPublisher,
        service: ForecastingService,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.source = source
        self.publisher = publisher
        self.service = service
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def run(self, as_of: date | None = None) -> RunSummary:
        started = self.clock()
        run_id = started.strftime("%Y%m%dT%H%M%S%fZ")
        observations = self.source.read()
        forecasts, metrics, rejections = self.service.forecast(observations, as_of)
        self.publisher.publish(forecasts, metrics, rejections, run_id)
        return RunSummary(run_id, len(observations), len(forecasts), len(metrics), len(rejections))
