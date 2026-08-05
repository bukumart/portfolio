from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from ..domain import Item, Outlet, Sale, Tenant


class SQLiteWarehouse:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.connection = sqlite3.connect(path)
        self.connection.execute("PRAGMA foreign_keys = ON")

    def migrate(self) -> None:
        schema = Path(__file__).parents[3] / "migrations" / "001_initial.sql"
        self.connection.executescript(schema.read_text(encoding="utf-8"))

    def begin_run(self, started_at: datetime) -> str:
        run_id = str(uuid4())
        self.connection.execute(
            "INSERT INTO pipeline_run(run_id, started_at, status) VALUES (?, ?, 'running')",
            (run_id, started_at.isoformat()),
        )
        self.connection.commit()
        return run_id

    def load_dimensions(
        self, tenants: Iterable[Tenant], outlets: Iterable[Outlet], items: Iterable[Item]
    ) -> int:
        tenant_rows = list(tenants)
        outlet_rows = list(outlets)
        item_rows = list(items)
        with self.connection:
            self.connection.executemany(
                """INSERT INTO dim_tenant(source_key,name,region) VALUES(?,?,?)
                ON CONFLICT(source_key) DO UPDATE SET name=excluded.name,region=excluded.region""",
                [(x.source_key, x.name, x.region) for x in tenant_rows],
            )
            self.connection.executemany(
                """INSERT INTO dim_outlet(tenant_id,source_key,name,city)
                SELECT tenant_id,?,?,? FROM dim_tenant WHERE source_key=?
                ON CONFLICT(tenant_id,source_key) DO UPDATE SET
                name=excluded.name,city=excluded.city""",
                [(x.source_key, x.name, x.city, x.tenant_key) for x in outlet_rows],
            )
            self.connection.executemany(
                """INSERT INTO dim_item(tenant_id,source_key,name,category)
                SELECT tenant_id,?,?,? FROM dim_tenant WHERE source_key=?
                ON CONFLICT(tenant_id,source_key) DO UPDATE SET
                name=excluded.name,category=excluded.category""",
                [(x.source_key, x.name, x.category, x.tenant_key) for x in item_rows],
            )
        return len(tenant_rows) + len(outlet_rows) + len(item_rows)

    def load_sales(self, sales: Iterable[Sale]) -> int:
        accepted = [sale for sale in sales if sale.status == "completed"]
        if not accepted:
            return 0
        dates = sorted({sale.business_date.isoformat() for sale in accepted})
        with self.connection:
            self.connection.executemany(
                "INSERT OR IGNORE INTO dim_date(date_key,year,month,day) VALUES(?,?,?,?)",
                [(d, int(d[:4]), int(d[5:7]), int(d[8:10])) for d in dates],
            )
            for sale in accepted:
                cursor = self.connection.execute(
                    """INSERT INTO stg_sale_event(
                    event_id,tenant_id,outlet_id,item_id,date_key,quantity,gross_amount,
                    discount_amount,net_amount,occurred_at)
                    SELECT ?,t.tenant_id,o.outlet_id,i.item_id,?,?,?,?,?,?
                    FROM dim_tenant t
                    JOIN dim_outlet o ON o.tenant_id=t.tenant_id AND o.source_key=?
                    JOIN dim_item i ON i.tenant_id=t.tenant_id AND i.source_key=?
                    WHERE t.source_key=?
                    ON CONFLICT(event_id) DO UPDATE SET
                    quantity=excluded.quantity,gross_amount=excluded.gross_amount,
                    discount_amount=excluded.discount_amount,net_amount=excluded.net_amount,
                    occurred_at=excluded.occurred_at""",
                    (
                        sale.event_id,
                        sale.business_date.isoformat(),
                        str(sale.quantity),
                        str(sale.gross_amount),
                        str(sale.discount_amount),
                        str(sale.net_amount),
                        sale.occurred_at.isoformat(),
                        sale.outlet_key,
                        sale.item_key,
                        sale.tenant_key,
                    ),
                )
                if cursor.rowcount == 0:
                    raise ValueError(f"unresolved dimension for event {sale.event_id}")
            placeholders = ",".join("?" for _ in dates)
            self.connection.execute(
                f"DELETE FROM fact_sales_daily WHERE date_key IN ({placeholders})", dates
            )
            self.connection.execute(
                f"""INSERT INTO fact_sales_daily(
                date_key,tenant_id,outlet_id,item_id,order_count,quantity,gross_amount,
                discount_amount,net_amount)
                SELECT date_key,tenant_id,outlet_id,item_id,COUNT(*),SUM(quantity),
                SUM(gross_amount),SUM(discount_amount),SUM(net_amount)
                FROM stg_sale_event WHERE date_key IN ({placeholders})
                GROUP BY date_key,tenant_id,outlet_id,item_id""",
                dates,
            )
            latest = max(sale.occurred_at for sale in accepted).isoformat()
            self.connection.execute(
                """INSERT INTO pipeline_watermark(stream,high_watermark,updated_at)
                VALUES('sales',?,?)
                ON CONFLICT(stream) DO UPDATE SET high_watermark=excluded.high_watermark,
                updated_at=excluded.updated_at""",
                (latest, datetime.now(UTC).isoformat()),
            )
        return len(accepted)

    def watermark(self, stream: str) -> datetime | None:
        row = self.connection.execute(
            "SELECT high_watermark FROM pipeline_watermark WHERE stream=?", (stream,)
        ).fetchone()
        return datetime.fromisoformat(row[0]) if row else None

    def finish_run(
        self, run_id: str, status: str, rows_loaded: int, message: str | None = None
    ) -> None:
        self.connection.execute(
            """UPDATE pipeline_run SET finished_at=?,status=?,rows_loaded=?,message=?
            WHERE run_id=?""",
            (datetime.now(UTC).isoformat(), status, rows_loaded, message, run_id),
        )
        self.connection.commit()
