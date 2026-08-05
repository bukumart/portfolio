from __future__ import annotations

from datetime import date, timedelta
from math import sqrt
from statistics import fmean

from mira.domain.errors import ValidationError
from mira.domain.models import ForecastPoint, Observation


class ForecastService:
    """Deterministic level-and-trend forecast with empirical uncertainty bounds."""

    def forecast(
        self,
        observations: list[Observation],
        start: date,
        end: date,
        *,
        smoothing: float = 0.35,
    ) -> list[ForecastPoint]:
        if not 0 < smoothing <= 1:
            raise ValidationError("smoothing must be in the interval (0, 1]")
        if end < start:
            raise ValidationError("forecast end cannot precede start")
        series = self._prepare(observations)
        if start <= series[-1].observed_on:
            raise ValidationError("forecast start must be after the latest observation")

        level = series[0].value
        residuals: list[float] = []
        for point in series[1:]:
            residuals.append(point.value - level)
            level = smoothing * point.value + (1 - smoothing) * level

        recent = series[-min(14, len(series)) :]
        elapsed = (recent[-1].observed_on - recent[0].observed_on).days
        trend = 0.0 if elapsed == 0 else (recent[-1].value - recent[0].value) / elapsed
        sigma = sqrt(fmean(value * value for value in residuals)) if residuals else 0.0
        output: list[ForecastPoint] = []
        current = start
        while current <= end:
            horizon = (current - series[-1].observed_on).days
            value = max(0.0, level + trend * horizon)
            interval = 1.96 * sigma * sqrt(horizon)
            output.append(
                ForecastPoint(
                    current,
                    round(value, 4),
                    round(max(0.0, value - interval), 4),
                    round(value + interval, 4),
                    {"model": "damped_level_trend", "horizon_days": float(horizon)},
                )
            )
            current += timedelta(days=1)
        return output

    @staticmethod
    def _prepare(observations: list[Observation]) -> list[Observation]:
        if len(observations) < 3:
            raise ValidationError("at least three observations are required")
        ordered = sorted(observations, key=lambda item: item.observed_on)
        if len({item.observed_on for item in ordered}) != len(ordered):
            raise ValidationError("observation dates must be unique")
        return ordered

