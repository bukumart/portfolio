from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from metricforge.domain.errors import ConcurrentRunError
from metricforge.domain.models import MetricPoint, RunWindow


class SqliteMetricsRepository:
    """Reference warehouse adapter with transactional, idempotent publication."""

    def __init__(self, database: Path) -> None:
        self.database = database

    def migrate(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS daily_metrics (
                    tenant_id TEXT NOT NULL,
                    metric_date TEXT NOT NULL,
                    metric_name TEXT NOT NULL,
                    value TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    PRIMARY KEY (tenant_id, metric_date, metric_name)
                );
                CREATE TABLE IF NOT EXISTS pipeline_state (
                    pipeline_name TEXT PRIMARY KEY,
                    window_end TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def publish(self, points: list[MetricPoint], window: RunWindow, run_id: str) -> None:
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT window_end FROM pipeline_state WHERE pipeline_name = ?",
                ("daily_metrics",),
            ).fetchone()
            if current and datetime.fromisoformat(current[0]) > window.end:
                raise ConcurrentRunError("refusing to overwrite a newer published window")
            connection.executemany(
                """
                INSERT INTO daily_metrics
                    (tenant_id, metric_date, metric_name, value, run_id)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (tenant_id, metric_date, metric_name) DO UPDATE SET
                    value = excluded.value,
                    run_id = excluded.run_id
                """,
                [
                    (
                        point.tenant_id,
                        point.metric_date.isoformat(),
                        point.metric_name.value,
                        str(point.value),
                        point.run_id,
                    )
                    for point in points
                ],
            )
            connection.execute(
                """
                INSERT INTO pipeline_state (pipeline_name, window_end, run_id, updated_at)
                VALUES (?, ?, ?, datetime('now'))
                ON CONFLICT (pipeline_name) DO UPDATE SET
                    window_end = excluded.window_end,
                    run_id = excluded.run_id,
                    updated_at = excluded.updated_at
                """,
                ("daily_metrics", window.end.isoformat(), run_id),
            )

    def checkpoint(self) -> str | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT window_end FROM pipeline_state WHERE pipeline_name = ?",
                ("daily_metrics",),
            ).fetchone()
            return str(row[0]) if row else None

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database, isolation_level=None)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection

