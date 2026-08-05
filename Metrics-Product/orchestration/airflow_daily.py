"""Optional Airflow DAG factory; Airflow is intentionally an integration boundary."""

from __future__ import annotations

from datetime import datetime

try:
    from airflow.decorators import dag, task
except ImportError:  # pragma: no cover - optional deployment dependency
    dag = task = None


if dag is not None:

    @dag(
        dag_id="metricforge_daily",
        schedule="@daily",
        start_date=datetime(2026, 1, 1),
        catchup=True,
        max_active_runs=1,
        tags=["analytics", "metrics"],
    )
    def metricforge_daily():
        @task(retries=2)
        def aggregate(data_interval_start: str, data_interval_end: str) -> None:
            from metricforge.cli import main

            main(
                [
                    "run",
                    "--source",
                    "/data/events.csv",
                    "--start",
                    data_interval_start,
                    "--end",
                    data_interval_end,
                ]
            )

        aggregate("{{ data_interval_start }}", "{{ data_interval_end }}")

    metricforge_daily()

