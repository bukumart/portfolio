import sqlite3
from pathlib import Path

from tenant_warehouse.adapters.csv_source import CsvSource
from tenant_warehouse.adapters.sqlite_warehouse import SQLiteWarehouse
from tenant_warehouse.pipeline import WarehousePipeline


def make_source(root: Path) -> CsvSource:
    root.mkdir()
    (root / "tenants.csv").write_text(
        "tenant_key,name,region\nt-1,Tenant One,East\n", encoding="utf-8"
    )
    (root / "outlets.csv").write_text(
        "tenant_key,outlet_key,name,city\nt-1,o-1,Outlet One,Jakarta\n", encoding="utf-8"
    )
    (root / "items.csv").write_text(
        "tenant_key,item_key,name,category\nt-1,i-1,Item One,Main\n", encoding="utf-8"
    )
    (root / "sales.csv").write_text(
        "event_id,tenant_key,outlet_key,item_key,occurred_at,quantity,gross_amount,"
        "discount_amount,status\n"
        "e-1,t-1,o-1,i-1,2026-01-02T03:00:00Z,2,100,10,completed\n"
        "e-2,t-1,o-1,i-1,2026-01-02T04:00:00Z,1,50,0,completed\n"
        "e-3,t-1,o-1,i-1,2026-01-02T05:00:00Z,1,50,0,voided\n",
        encoding="utf-8",
    )
    return CsvSource(root)


def test_pipeline_is_idempotent_and_aggregates_daily(tmp_path: Path) -> None:
    source = make_source(tmp_path / "source")
    database = tmp_path / "warehouse.db"

    WarehousePipeline(source, SQLiteWarehouse(database)).run()
    WarehousePipeline(source, SQLiteWarehouse(database)).run()

    connection = sqlite3.connect(database)
    fact = connection.execute(
        "SELECT order_count,quantity,gross_amount,discount_amount,net_amount FROM fact_sales_daily"
    ).fetchone()
    assert fact == (2, 3, 150, 10, 140)
    assert connection.execute("SELECT COUNT(*) FROM stg_sale_event").fetchone()[0] == 2
    assert (
        connection.execute("SELECT COUNT(*) FROM pipeline_run WHERE status='succeeded'").fetchone()[
            0
        ]
        == 2
    )


def test_unresolved_dimension_marks_run_failed(tmp_path: Path) -> None:
    source = make_source(tmp_path / "source")
    sales = tmp_path / "source" / "sales.csv"
    sales.write_text(
        sales.read_text(encoding="utf-8").replace("o-1,i-1", "missing,i-1"),
        encoding="utf-8",
    )
    database = tmp_path / "warehouse.db"

    try:
        WarehousePipeline(source, SQLiteWarehouse(database)).run()
    except ValueError:
        pass
    else:
        raise AssertionError("expected unresolved dimension failure")

    connection = sqlite3.connect(database)
    assert connection.execute("SELECT status FROM pipeline_run").fetchone()[0] == "failed"
