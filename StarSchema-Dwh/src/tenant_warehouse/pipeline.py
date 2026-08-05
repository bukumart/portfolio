from __future__ import annotations

from datetime import UTC, datetime, timedelta

from .ports import Source, Warehouse


class WarehousePipeline:
    def __init__(self, source: Source, warehouse: Warehouse, lookback_days: int = 3) -> None:
        self.source = source
        self.warehouse = warehouse
        self.lookback = timedelta(days=lookback_days)

    def run(self) -> int:
        self.warehouse.migrate()
        run_id = self.warehouse.begin_run(datetime.now(UTC))
        loaded = 0
        try:
            loaded += self.warehouse.load_dimensions(
                self.source.tenants(), self.source.outlets(), self.source.items()
            )
            watermark = self.warehouse.watermark("sales")
            changed_since = watermark - self.lookback if watermark else None
            loaded += self.warehouse.load_sales(self.source.sales(changed_since))
        except Exception as exc:
            self.warehouse.finish_run(run_id, "failed", loaded, str(exc)[:500])
            raise
        self.warehouse.finish_run(run_id, "succeeded", loaded)
        return loaded
