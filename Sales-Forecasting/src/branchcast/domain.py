"""Domain types and rules. This module has no infrastructure dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum


class NegativeForecastPolicy(str, Enum):
    ALLOW = "allow"
    FLOOR_ZERO = "floor_zero"


@dataclass(frozen=True, slots=True)
class SalesObservation:
    tenant_id: str
    branch_id: str
    sales_date: date
    gross_sales: float
    discounts: float = 0.0
    refunds: float = 0.0
    non_sales: float = 0.0

    @property
    def net_sales(self) -> float:
        return self.gross_sales - self.discounts - self.refunds - self.non_sales


@dataclass(frozen=True, slots=True)
class DailyValue:
    day: date
    value: float


@dataclass(frozen=True, slots=True)
class Forecast:
    tenant_id: str
    branch_id: str
    forecast_date: date
    predicted_net_sales: float
    model_name: str
    trained_through: date


@dataclass(frozen=True, slots=True)
class ModelMetric:
    tenant_id: str
    branch_id: str
    model_name: str
    mae: float
    smape: float
    validation_points: int
    selected: bool


@dataclass(frozen=True, slots=True)
class Rejection:
    tenant_id: str
    branch_id: str
    reason: str


class DataContractError(ValueError):
    """Raised when input violates the public data contract."""

