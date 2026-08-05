"""Command-line entry point."""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict
from datetime import date
from pathlib import Path

from .adapters import AtomicCsvPublisher, CsvSalesSource
from .config import Settings
from .service import ForecastingService, Pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="branchcast", description="Forecast daily branch net sales")
    parser.add_argument("--config", type=Path, help="Path to a JSON configuration file")
    parser.add_argument("--as-of", type=date.fromisoformat, help="Historical cutoff in YYYY-MM-DD format")
    parser.add_argument("--log-level", default="INFO", choices=("DEBUG", "INFO", "WARNING", "ERROR"))
    return parser


def main() -> int:
    args = build_parser().parse_args()
    logging.basicConfig(level=args.log_level, format="%(asctime)s %(levelname)s %(message)s")
    settings = Settings.from_json(args.config) if args.config else Settings.from_environment()
    pipeline = Pipeline(
        CsvSalesSource(settings.input_path),
        AtomicCsvPublisher(settings.output_directory),
        ForecastingService(settings),
    )
    summary = pipeline.run(args.as_of)
    print(json.dumps(asdict(summary), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

