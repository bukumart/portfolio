from __future__ import annotations

import argparse
from pathlib import Path

from .adapters.csv_source import CsvSource
from .adapters.sqlite_warehouse import SQLiteWarehouse
from .config import Settings
from .pipeline import WarehousePipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Load a multi-tenant analytics warehouse")
    parser.add_argument("--config", type=Path, default=Path("config/example.toml"))
    return parser


def main() -> None:
    args = build_parser().parse_args()
    settings = Settings.from_toml(args.config)
    loaded = WarehousePipeline(
        CsvSource(settings.source_path),
        SQLiteWarehouse(settings.warehouse_path),
        settings.lookback_days,
    ).run()
    print(f"Pipeline succeeded; processed {loaded} records")


if __name__ == "__main__":
    main()
