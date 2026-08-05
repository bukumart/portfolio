"""Command-line composition root."""

from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime
from pathlib import Path

from .adapters.csv_source import CsvBasketSource
from .adapters.sqlite_store import SqliteRecommendationStore
from .domain import RecommendationPolicy
from .service import AffinityEngine, BuildRecommendations


def _timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise argparse.ArgumentTypeError("timestamps must include a UTC offset")
    return parsed


def parser() -> argparse.ArgumentParser:
    command = argparse.ArgumentParser(prog="basket-affinity")
    command.add_argument("--input", type=Path, required=True, help="line-item CSV input")
    command.add_argument("--database", type=Path, required=True, help="SQLite output path")
    command.add_argument("--start", type=_timestamp, required=True, help="inclusive ISO-8601 time")
    command.add_argument("--end", type=_timestamp, required=True, help="exclusive ISO-8601 time")
    command.add_argument("--top-k", type=int, default=5)
    command.add_argument("--min-cooccurrence", type=int, default=2)
    command.add_argument("--min-confidence", type=float, default=0.0)
    command.add_argument("--min-lift", type=float, default=0.0)
    command.add_argument(
        "--log-level",
        choices=("DEBUG", "INFO", "WARNING", "ERROR"),
        default="INFO",
    )
    return command


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    logging.basicConfig(level=args.log_level, format="%(asctime)s %(levelname)s %(message)s")
    policy = RecommendationPolicy(
        top_k=args.top_k,
        min_cooccurrence=args.min_cooccurrence,
        min_confidence=args.min_confidence,
        min_lift=args.min_lift,
    )
    workflow = BuildRecommendations(
        CsvBasketSource(args.input),
        AffinityEngine(policy),
        SqliteRecommendationStore(args.database),
    )
    report = workflow.execute(start=args.start, end=args.end)
    print(
        json.dumps(
            {
                "version": report.version,
                "baskets_read": report.baskets_read,
                "baskets_used": report.baskets_used,
                "recommendations_published": report.recommendations_published,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
