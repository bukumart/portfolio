"""Environment-backed runtime configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _positive_int(name: str, default: int) -> int:
    raw = os.getenv(name, str(default))
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


@dataclass(frozen=True, slots=True)
class Settings:
    """Validated process settings; secrets remain outside source control."""

    database_url: str
    lookback_days: int = 90
    top_k: int = 5
    minimum_events: int = 2
    batch_size: int = 5_000

    @classmethod
    def from_env(cls) -> Settings:
        url = os.getenv("MENU_REC_DATABASE_URL", "").strip()
        if not url:
            raise ValueError("MENU_REC_DATABASE_URL is required")
        return cls(
            database_url=url,
            lookback_days=_positive_int("MENU_REC_LOOKBACK_DAYS", 90),
            top_k=_positive_int("MENU_REC_TOP_K", 5),
            minimum_events=_positive_int("MENU_REC_MINIMUM_EVENTS", 2),
            batch_size=_positive_int("MENU_REC_BATCH_SIZE", 5_000),
        )
