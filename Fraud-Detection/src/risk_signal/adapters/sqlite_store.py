"""Transactional SQLite store with idempotent upserts."""

import json
import sqlite3
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Sequence

from ..domain import ActorSignal, DailySignal


class SqliteSignalStore:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(path)
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._migrate()

    def _migrate(self) -> None:
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS daily_signals (
                signal_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, location_id TEXT NOT NULL,
                business_date TEXT NOT NULL, payload TEXT NOT NULL, updated_at TEXT NOT NULL
                DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS actor_signals (
                signal_id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, location_id TEXT NOT NULL,
                business_date TEXT NOT NULL, actor_id TEXT NOT NULL, payload TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS ix_daily_scope
                ON daily_signals (tenant_id, location_id, business_date);
            CREATE INDEX IF NOT EXISTS ix_actor_scope
                ON actor_signals (tenant_id, location_id, business_date);
            """
        )

    def replace_window(
        self,
        start: datetime,
        end: datetime,
        daily: Sequence[DailySignal],
        actors: Sequence[ActorSignal],
    ) -> None:
        """Replace one UTC business-date window in a single transaction."""
        start_day = start.astimezone(UTC).date().isoformat()
        end_day = end.astimezone(UTC).date().isoformat()
        values = [
            (r.signal_id, r.tenant_id, r.location_id, r.business_date, _json(r)) for r in daily
        ]
        actor_values = [
            (r.signal_id, r.tenant_id, r.location_id, r.business_date, r.actor_id, _json(r))
            for r in actors
        ]
        with self._connection:
            self._connection.execute(
                "DELETE FROM actor_signals WHERE business_date >= ? AND business_date < ?",
                (start_day, end_day),
            )
            self._connection.execute(
                "DELETE FROM daily_signals WHERE business_date >= ? AND business_date < ?",
                (start_day, end_day),
            )
            self._connection.executemany(
                """INSERT INTO daily_signals
                (signal_id, tenant_id, location_id, business_date, payload)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(signal_id) DO UPDATE SET payload=excluded.payload,
                updated_at=CURRENT_TIMESTAMP""",
                values,
            )
            self._connection.executemany(
                """INSERT INTO actor_signals
                (signal_id, tenant_id, location_id, business_date, actor_id, payload)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(signal_id) DO UPDATE SET payload=excluded.payload,
                updated_at=CURRENT_TIMESTAMP""",
                actor_values,
            )

    def close(self) -> None:
        self._connection.close()


def _json(record: DailySignal | ActorSignal) -> str:
    return json.dumps(asdict(record), default=str, separators=(",", ":"), sort_keys=True)
