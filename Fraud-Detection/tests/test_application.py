from datetime import UTC, datetime
from pathlib import Path
import tempfile
import unittest

from risk_signal.adapters.csv_source import CsvEventSource
from risk_signal.adapters.sqlite_store import SqliteSignalStore
from risk_signal.application import Pipeline
from risk_signal.policy import RiskPolicy


class PipelineTests(unittest.TestCase):
    def test_pipeline_reads_window_and_upserts_idempotently(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "events.csv"
            source.write_text(
                "event_id,tenant_id,location_id,occurred_at,kind,amount,actor_id,session_seconds\n"
                "1,t1,l1,2026-01-02T10:00:00+00:00,sale,1000,,120\n"
                "2,t1,l1,2026-01-02T11:00:00+00:00,removal,80,a1,\n"
                "3,t1,l1,2025-12-01T11:00:00+00:00,void,999,,\n",
                encoding="utf-8",
            )
            store = SqliteSignalStore(root / "signals.db")
            pipeline = Pipeline(CsvEventSource(source), store, RiskPolicy())
            start = datetime(2026, 1, 1, tzinfo=UTC)
            end = datetime(2026, 2, 1, tzinfo=UTC)
            self.assertEqual(pipeline.run(start, end).daily_signals, 1)
            self.assertEqual(pipeline.run(start, end).actor_signals, 1)
            count = store._connection.execute("SELECT COUNT(*) FROM daily_signals").fetchone()[0]
            self.assertEqual(count, 1)
            source.write_text(
                "event_id,tenant_id,location_id,occurred_at,kind,amount,actor_id,session_seconds\n"
                "1,t1,l1,2026-01-02T10:00:00+00:00,sale,1000,,120\n",
                encoding="utf-8",
            )
            self.assertEqual(pipeline.run(start, end).actor_signals, 0)
            actor_count = store._connection.execute("SELECT COUNT(*) FROM actor_signals").fetchone()[0]
            self.assertEqual(actor_count, 0)
            store.close()
