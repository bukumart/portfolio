"""Application boundaries for input and publication adapters."""

from __future__ import annotations

from typing import Protocol, Sequence

from .domain import Forecast, ModelMetric, Rejection, SalesObservation


class SalesSource(Protocol):
    def read(self) -> list[SalesObservation]: ...


class ForecastPublisher(Protocol):
    def publish(
        self,
        forecasts: Sequence[Forecast],
        metrics: Sequence[ModelMetric],
        rejections: Sequence[Rejection],
        run_id: str,
    ) -> None: ...

