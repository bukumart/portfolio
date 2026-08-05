"""Command-line entry point."""

import argparse
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from .adapters.csv_source import CsvEventSource
from .adapters.sqlite_store import SqliteSignalStore
from .application import Pipeline
from .policy import RiskPolicy


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Generate explainable transaction risk signals")
    result.add_argument("--input", type=Path, required=True, help="event CSV file")
    result.add_argument("--output", type=Path, required=True, help="SQLite output database")
    result.add_argument("--start", type=datetime.fromisoformat, required=True)
    result.add_argument("--end", type=datetime.fromisoformat, required=True)
    result.add_argument("--warning-ratio", type=Decimal, default=Decimal("0.05"))
    result.add_argument("--critical-ratio", type=Decimal, default=Decimal("0.15"))
    return result


def main() -> None:
    args = parser().parse_args()
    policy = RiskPolicy(
        exception_ratio_warning=args.warning_ratio,
        exception_ratio_critical=args.critical_ratio,
    )
    store = SqliteSignalStore(args.output)
    try:
        summary = Pipeline(CsvEventSource(args.input), store, policy).run(args.start, args.end)
    finally:
        store.close()
    print(json.dumps({"daily_signals": summary.daily_signals, "actor_signals": summary.actor_signals}))


if __name__ == "__main__":
    main()
