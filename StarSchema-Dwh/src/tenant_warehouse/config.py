from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    source_path: Path
    warehouse_path: Path
    lookback_days: int = 3
    currency: str = "IDR"

    @classmethod
    def from_toml(cls, path: Path) -> Settings:
        with path.open("rb") as stream:
            raw = tomllib.load(stream)
        source = raw["source"]
        warehouse = raw["warehouse"]
        if source.get("kind") != "csv":
            raise ValueError("This distribution supports source.kind='csv'")
        url = str(warehouse["url"])
        prefix = "sqlite:///"
        if not url.startswith(prefix):
            raise ValueError("This distribution supports sqlite:/// warehouse URLs")
        pipeline = raw.get("pipeline", {})
        lookback = int(pipeline.get("lookback_days", 3))
        if lookback < 0:
            raise ValueError("lookback_days must be non-negative")
        return cls(
            source_path=Path(source["path"]),
            warehouse_path=Path(url.removeprefix(prefix)),
            lookback_days=lookback,
            currency=str(pipeline.get("currency", "IDR")).upper(),
        )
