"""Optional Airflow entry point; all runtime values are supplied by environment variables."""

from __future__ import annotations

import os
from datetime import timedelta

import pendulum
from airflow.decorators import dag, task


@dag(
    dag_id="tenant_analytics_warehouse",
    schedule=os.getenv("WAREHOUSE_SCHEDULE", "15 3 * * *"),
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["analytics", "warehouse"],
)
def tenant_analytics_warehouse():  # type: ignore[no-untyped-def]
    @task(execution_timeout=timedelta(hours=1))
    def load() -> None:
        from pathlib import Path

        from tenant_warehouse.adapters.csv_source import CsvSource
        from tenant_warehouse.adapters.sqlite_warehouse import SQLiteWarehouse
        from tenant_warehouse.config import Settings
        from tenant_warehouse.pipeline import WarehousePipeline

        settings = Settings.from_toml(Path(os.environ["WAREHOUSE_CONFIG"]))
        WarehousePipeline(
            CsvSource(settings.source_path),
            SQLiteWarehouse(settings.warehouse_path),
            settings.lookback_days,
        ).run()

    load()


tenant_analytics_warehouse()
