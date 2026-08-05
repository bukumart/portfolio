from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PlanningConfig:
    """Validated runtime policy for forecasting and replenishment."""

    horizon_days: int = 28
    validation_days: int = 14
    lookback_days: int = 84
    minimum_history_days: int = 14
    missing_sales_as_zero: bool = True

    def __post_init__(self) -> None:
        positive = {
            "horizon_days": self.horizon_days,
            "validation_days": self.validation_days,
            "lookback_days": self.lookback_days,
            "minimum_history_days": self.minimum_history_days,
        }
        for name, value in positive.items():
            if value <= 0:
                raise ValueError(f"{name} must be greater than zero")
        if self.minimum_history_days > self.lookback_days:
            raise ValueError("minimum_history_days cannot exceed lookback_days")

