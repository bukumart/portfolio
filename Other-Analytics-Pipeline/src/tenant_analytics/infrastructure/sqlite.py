"""Transactional SQLite serving and checkpoint adapter for local deployments."""

import sqlite3
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Iterable

from tenant_analytics.domain.models import DailyMetric


class SQLiteRepository:
    def __init__(self, path: str | Path) -> None:
        self._path = str(path)
        with self._connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS daily_metrics (
                    tenant_id TEXT NOT NULL, metric_date TEXT NOT NULL,
                    category TEXT NOT NULL, event_count INTEGER NOT NULL CHECK (event_count >= 0),
                    total_value TEXT NOT NULL, PRIMARY KEY (tenant_id, metric_date, category));
                CREATE TABLE IF NOT EXISTS pipeline_checkpoints (
                    pipeline_name TEXT PRIMARY KEY, watermark TEXT NOT NULL);
            """)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path)

    def upsert(self, metrics: Iterable[DailyMetric]) -> int:
        rows = [(m.tenant_id, m.metric_date, m.category, m.event_count, str(m.total_value))
                for m in metrics]
        with self._connect() as connection:
            connection.executemany("""
                INSERT INTO daily_metrics VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (tenant_id, metric_date, category) DO UPDATE SET
                    event_count = excluded.event_count, total_value = excluded.total_value
            """, rows)
        return len(rows)

    def get(self, pipeline_name: str) -> datetime | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT watermark FROM pipeline_checkpoints WHERE pipeline_name = ?",
                (pipeline_name,)).fetchone()
        return datetime.fromisoformat(row[0]) if row else None

    def save(self, pipeline_name: str, watermark: datetime) -> None:
        current = self.get(pipeline_name)
        if current is not None and watermark < current:
            raise ValueError("checkpoint cannot move backwards")
        with self._connect() as connection:
            connection.execute("""
                INSERT INTO pipeline_checkpoints VALUES (?, ?)
                ON CONFLICT (pipeline_name) DO UPDATE SET watermark = excluded.watermark
            """, (pipeline_name, watermark.isoformat()))

    def metrics(self) -> list[DailyMetric]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT tenant_id, metric_date, category, event_count, total_value "
                "FROM daily_metrics ORDER BY tenant_id, metric_date, category").fetchall()
        return [DailyMetric(row[0], row[1], row[2], row[3], Decimal(row[4])) for row in rows]
