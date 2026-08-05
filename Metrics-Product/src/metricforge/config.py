from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    warehouse_path: Path
    max_duplicate_ratio: float

    @classmethod
    def from_environment(cls) -> Settings:
        return cls(
            warehouse_path=Path(os.getenv("METRICFORGE_WAREHOUSE", "metricforge.db")),
            max_duplicate_ratio=float(os.getenv("METRICFORGE_MAX_DUPLICATE_RATIO", "0.05")),
        )

