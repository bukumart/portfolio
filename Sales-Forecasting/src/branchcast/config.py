"""Typed pipeline configuration loaded from JSON or environment variables."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from .domain import NegativeForecastPolicy


@dataclass(frozen=True, slots=True)
class Settings:
    input_path: Path
    output_directory: Path
    forecast_horizon_days: int = 30
    minimum_history_days: int = 90
    minimum_observed_days: int = 45
    activity_window_days: int = 30
    validation_days: int = 14
    season_length_days: int = 7
    negative_forecast_policy: NegativeForecastPolicy = NegativeForecastPolicy.FLOOR_ZERO

    def __post_init__(self) -> None:
        positive = {
            "forecast_horizon_days": self.forecast_horizon_days,
            "minimum_history_days": self.minimum_history_days,
            "minimum_observed_days": self.minimum_observed_days,
            "activity_window_days": self.activity_window_days,
            "validation_days": self.validation_days,
            "season_length_days": self.season_length_days,
        }
        invalid = [name for name, value in positive.items() if value < 1]
        if invalid:
            raise ValueError(f"Settings must be positive: {', '.join(invalid)}")
        if self.validation_days >= self.minimum_history_days:
            raise ValueError("validation_days must be smaller than minimum_history_days")

    @classmethod
    def from_json(cls, path: Path) -> "Settings":
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["input_path"] = Path(raw["input_path"])
        raw["output_directory"] = Path(raw["output_directory"])
        raw["negative_forecast_policy"] = NegativeForecastPolicy(
            raw.get("negative_forecast_policy", "floor_zero")
        )
        return cls(**raw)

    @classmethod
    def from_environment(cls) -> "Settings":
        required = ("BRANCHCAST_INPUT_PATH", "BRANCHCAST_OUTPUT_DIRECTORY")
        missing = [key for key in required if not os.getenv(key)]
        if missing:
            raise ValueError(f"Missing environment variables: {', '.join(missing)}")
        return cls(
            input_path=Path(os.environ[required[0]]),
            output_directory=Path(os.environ[required[1]]),
            forecast_horizon_days=int(os.getenv("BRANCHCAST_HORIZON_DAYS", "30")),
            minimum_history_days=int(os.getenv("BRANCHCAST_MIN_HISTORY_DAYS", "90")),
            minimum_observed_days=int(os.getenv("BRANCHCAST_MIN_OBSERVED_DAYS", "45")),
            activity_window_days=int(os.getenv("BRANCHCAST_ACTIVITY_WINDOW_DAYS", "30")),
            validation_days=int(os.getenv("BRANCHCAST_VALIDATION_DAYS", "14")),
            season_length_days=int(os.getenv("BRANCHCAST_SEASON_DAYS", "7")),
            negative_forecast_policy=NegativeForecastPolicy(
                os.getenv("BRANCHCAST_NEGATIVE_POLICY", "floor_zero")
            ),
        )

