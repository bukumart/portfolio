from datetime import UTC, datetime

import pytest

from metricforge.adapters.csv_source import CsvEventSource
from metricforge.domain.errors import ContractViolation
from metricforge.domain.models import RunWindow

WINDOW = RunWindow(
    datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC)
)


def test_csv_source_filters_to_requested_window(tmp_path) -> None:
    source = tmp_path / "events.csv"
    source.write_text(
        "event_id,tenant_id,occurred_at,kind,amount,user_id,dimensions\n"
        '1,a,2026-01-01T12:00:00+00:00,order_completed,10,,"{}"\n'
        '2,a,2026-01-02T12:00:00+00:00,order_completed,20,,"{}"\n',
        encoding="utf-8",
    )
    assert [event.event_id for event in CsvEventSource(source).read(WINDOW)] == ["1"]


def test_csv_source_reports_contract_error_with_line_number(tmp_path) -> None:
    source = tmp_path / "events.csv"
    source.write_text(
        "event_id,tenant_id,occurred_at,kind\n"
        "1,a,not-a-date,order_completed\n",
        encoding="utf-8",
    )
    with pytest.raises(ContractViolation, match="row 2"):
        list(CsvEventSource(source).read(WINDOW))

