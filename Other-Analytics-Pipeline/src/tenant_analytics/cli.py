"""Local demonstration CLI; production schedulers call the same use case."""

import argparse
import json
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from tenant_analytics.application.pipeline import Pipeline
from tenant_analytics.domain.models import AnalyticsEvent, Tenant
from tenant_analytics.infrastructure.memory import MemoryCatalog, MemoryEventSource
from tenant_analytics.infrastructure.sqlite import SQLiteRepository


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the example tenant analytics pipeline")
    parser.add_argument("--database", default="analytics.db", help="SQLite output path")
    args = parser.parse_args()
    now = datetime.now(UTC)
    repository = SQLiteRepository(args.database)
    pipeline = Pipeline(
        name="daily_activity", catalog=MemoryCatalog((Tenant("demo", "local"),)),
        source=MemoryEventSource((
            AnalyticsEvent("sample-1", "demo", now - timedelta(seconds=1), "order", Decimal("12.50")),)),
        store=repository, checkpoints=repository)
    print(json.dumps(asdict(pipeline.run(until=now)), default=str))


if __name__ == "__main__":
    main()
