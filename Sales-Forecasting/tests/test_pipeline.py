import json
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from branchcast.adapters import AtomicCsvPublisher
from branchcast.config import Settings
from branchcast.domain import SalesObservation
from branchcast.service import ForecastingService, Pipeline


class MemorySource:
    def read(self):
        start = date(2026, 1, 1)
        return [SalesObservation("t", "b", start + timedelta(days=i), 100 + (i % 7) * 10) for i in range(28)]


class PipelineTest(unittest.TestCase):
    def test_publishes_complete_versioned_run(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            config = Settings(Path("unused"), output, 3, 21, 14, 7, 7, 7)
            clock = lambda: datetime(2026, 2, 1, tzinfo=timezone.utc)
            summary = Pipeline(MemorySource(), AtomicCsvPublisher(output), ForecastingService(config), clock).run()
            latest = json.loads((output / "latest.json").read_text(encoding="utf-8"))
            run_path = output / latest["path"]
            self.assertEqual(summary.forecast_rows, 3)
            self.assertTrue((run_path / "forecasts.csv").is_file())
            self.assertEqual(latest["status"], "succeeded")


if __name__ == "__main__":
    unittest.main()

