"""Small, explainable forecasting strategies implemented with the standard library."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol, Sequence

from .domain import DailyValue


class FittedModel(Protocol):
    name: str
    def predict(self, days: Sequence[date]) -> list[float]: ...


class ModelStrategy(Protocol):
    name: str
    def fit(self, series: Sequence[DailyValue]) -> FittedModel: ...


@dataclass(frozen=True, slots=True)
class _SeasonalFit:
    name: str
    values: tuple[float, ...]

    def predict(self, days: Sequence[date]) -> list[float]:
        return [self.values[index % len(self.values)] for index, _ in enumerate(days)]


class SeasonalNaive:
    name = "seasonal_naive"

    def __init__(self, season_length: int = 7) -> None:
        self.season_length = season_length

    def fit(self, series: Sequence[DailyValue]) -> _SeasonalFit:
        if len(series) < self.season_length:
            raise ValueError("Series is shorter than season length")
        return _SeasonalFit(self.name, tuple(item.value for item in series[-self.season_length :]))


@dataclass(frozen=True, slots=True)
class _WeekdayMeanFit:
    name: str
    weekday_means: tuple[float, ...]

    def predict(self, days: Sequence[date]) -> list[float]:
        return [self.weekday_means[day.weekday()] for day in days]


class WeekdayMean:
    name = "weekday_mean"

    def fit(self, series: Sequence[DailyValue]) -> _WeekdayMeanFit:
        buckets: list[list[float]] = [[] for _ in range(7)]
        for item in series:
            buckets[item.day.weekday()].append(item.value)
        overall = sum(item.value for item in series) / len(series)
        means = tuple(sum(bucket) / len(bucket) if bucket else overall for bucket in buckets)
        return _WeekdayMeanFit(self.name, means)


@dataclass(frozen=True, slots=True)
class _LinearTrendFit:
    name: str
    intercept: float
    slope: float
    origin: date
    weekday_effects: tuple[float, ...]

    def predict(self, days: Sequence[date]) -> list[float]:
        return [
            self.intercept + self.slope * (day - self.origin).days + self.weekday_effects[day.weekday()]
            for day in days
        ]


class LinearTrend:
    """Least-squares trend plus residual weekday seasonality."""

    name = "linear_trend"

    def fit(self, series: Sequence[DailyValue]) -> _LinearTrendFit:
        count = len(series)
        xs = [(item.day - series[0].day).days for item in series]
        ys = [item.value for item in series]
        mean_x = sum(xs) / count
        mean_y = sum(ys) / count
        denominator = sum((x - mean_x) ** 2 for x in xs)
        slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denominator if denominator else 0.0
        intercept = mean_y - slope * mean_x
        residuals: list[list[float]] = [[] for _ in range(7)]
        for item, x, y in zip(series, xs, ys):
            residuals[item.day.weekday()].append(y - (intercept + slope * x))
        effects = tuple(sum(items) / len(items) if items else 0.0 for items in residuals)
        return _LinearTrendFit(self.name, intercept, slope, series[0].day, effects)

