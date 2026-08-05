import csv
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from basket_affinity.adapters.csv_source import CsvBasketSource
from basket_affinity.adapters.sqlite_store import SqliteRecommendationStore
from basket_affinity.domain import Recommendation

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def test_csv_source_groups_line_items_and_applies_half_open_window(tmp_path: Path) -> None:
    source_file = tmp_path / "input.csv"
    with source_file.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["basket_id", "tenant_id", "location_id", "occurred_at", "item_id"])
        writer.writerow(["one", "t", "l", "2026-01-01T00:00:00Z", "a"])
        writer.writerow(["one", "t", "l", "2026-01-01T00:00:00Z", "b"])
        writer.writerow(["two", "t", "l", "2026-02-01T00:00:00Z", "c"])

    rows = list(CsvBasketSource(source_file).read(start=NOW, end=datetime(2026, 2, 1, tzinfo=UTC)))

    assert len(rows) == 1
    assert rows[0].item_ids == ("a", "b")


def test_csv_source_reports_row_number_for_bad_timestamp(tmp_path: Path) -> None:
    source_file = tmp_path / "input.csv"
    source_file.write_text(
        "basket_id,tenant_id,location_id,occurred_at,item_id\n1,t,l,not-a-date,a\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="row 2"):
        list(CsvBasketSource(source_file).read(start=NOW, end=datetime.max.replace(tzinfo=UTC)))


def test_sqlite_publish_switches_current_version_atomically(tmp_path: Path) -> None:
    database = tmp_path / "recommendations.db"
    store = SqliteRecommendationStore(database)
    row = Recommendation("t", "l", "a", "b", 1, 2, 1.0, 1.0, 1.0, NOW)

    first = store.publish([row])
    second = store.publish([])

    with closing(sqlite3.connect(database)) as connection:
        current = connection.execute("SELECT version FROM serving_pointer").fetchone()[0]
        visible_count = connection.execute(
            "SELECT COUNT(*) FROM current_recommendations"
        ).fetchone()[0]
        historical_count = connection.execute(
            "SELECT COUNT(*) FROM recommendations WHERE version = ?", (first,)
        ).fetchone()[0]
    assert current == second
    assert visible_count == 0
    assert historical_count == 1
