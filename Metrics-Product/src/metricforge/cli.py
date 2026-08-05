from __future__ import annotations

import argparse
import json
import logging
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from metricforge.adapters.csv_source import CsvEventSource
from metricforge.adapters.sqlite_repository import SqliteMetricsRepository
from metricforge.application.pipeline import MetricsPipeline
from metricforge.config import Settings
from metricforge.domain.models import RunWindow


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="metricforge")
    parser.add_argument("--log-level", default="INFO")
    subparsers = parser.add_subparsers(dest="command", required=True)
    migrate = subparsers.add_parser("migrate", help="Create warehouse tables")
    migrate.add_argument("--database", type=Path)
    run = subparsers.add_parser("run", help="Aggregate a bounded CSV event window")
    run.add_argument("--source", type=Path, required=True)
    run.add_argument("--database", type=Path)
    run.add_argument("--start", type=datetime.fromisoformat, required=True)
    run.add_argument("--end", type=datetime.fromisoformat, required=True)
    run.add_argument("--run-id")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper()),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    settings = Settings.from_environment()
    repository = SqliteMetricsRepository(args.database or settings.warehouse_path)
    repository.migrate()
    if args.command == "migrate":
        return 0
    result = MetricsPipeline(
        CsvEventSource(args.source),
        repository,
        max_duplicate_ratio=settings.max_duplicate_ratio,
    ).run(RunWindow(args.start, args.end), run_id=args.run_id)
    print(json.dumps({field: getattr(result, field) for field in result.__dataclass_fields__}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

