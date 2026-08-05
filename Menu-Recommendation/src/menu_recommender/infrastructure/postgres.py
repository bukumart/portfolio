"""PostgreSQL adapter with parameterized reads and atomic snapshot publication."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Engine, bindparam, text

from menu_recommender.domain.models import Audience, PurchaseEvent, Recommendation


class PostgresStore:
    def __init__(self, engine: Engine, *, batch_size: int = 5_000) -> None:
        self.engine = engine
        self.batch_size = batch_size

    def active_tenants(self) -> Iterable[str]:
        statement = text("SELECT tenant_id FROM tenants WHERE is_active ORDER BY tenant_id")
        with self.engine.connect() as connection:
            return [str(row.tenant_id) for row in connection.execute(statement)]

    def events(self, tenant_id: str, start: datetime, end: datetime) -> Iterator[PurchaseEvent]:
        statement = text(
            """
            SELECT tenant_id, order_id, occurred_at, location_id, item_id,
                   quantity, net_amount, customer_key
            FROM purchase_events
            WHERE tenant_id = :tenant_id
              AND occurred_at >= :start_at
              AND occurred_at < :end_at
            ORDER BY occurred_at, order_id, item_id
            """
        )
        with self.engine.connect().execution_options(yield_per=self.batch_size) as connection:
            for row in connection.execute(
                statement, {"tenant_id": tenant_id, "start_at": start, "end_at": end}
            ):
                yield PurchaseEvent(
                    tenant_id=str(row.tenant_id),
                    order_id=str(row.order_id),
                    occurred_at=row.occurred_at,
                    location_id=str(row.location_id),
                    item_id=str(row.item_id),
                    quantity=int(row.quantity),
                    net_amount=Decimal(row.net_amount),
                    customer_key=str(row.customer_key) if row.customer_key is not None else None,
                )

    def excluded_items(self, tenant_id: str) -> frozenset[str]:
        statement = text(
            """
            SELECT item_id FROM recommendation_exclusions
            WHERE tenant_id = :tenant_id AND is_active
            """
        )
        with self.engine.connect() as connection:
            rows = connection.execute(statement, {"tenant_id": tenant_id})
            return frozenset(str(row.item_id) for row in rows)

    def replace_snapshot(
        self, tenant_id: str, generated_at: datetime, rows: Iterable[Recommendation]
    ) -> int:
        materialized = list(rows)
        if any(row.tenant_id != tenant_id for row in materialized):
            raise ValueError("snapshot contains rows from a different tenant")
        insert = text(
            """
            INSERT INTO recommendation_snapshots
              (tenant_id, audience, subject_id, item_id, rank, score, generated_at, model_version)
            VALUES
              (:tenant_id, :audience, :subject_id, :item_id, :rank, :score,
               :generated_at, :model_version)
            """
        )
        with self.engine.begin() as connection:
            connection.execute(
                text("DELETE FROM recommendation_snapshots WHERE tenant_id = :tenant_id"),
                {"tenant_id": tenant_id},
            )
            if materialized:
                connection.execute(insert, [_recommendation_values(row) for row in materialized])
            connection.execute(
                text(
                    """
                    INSERT INTO recommendation_watermarks (tenant_id, generated_at)
                    VALUES (:tenant_id, :generated_at)
                    ON CONFLICT (tenant_id) DO UPDATE
                    SET generated_at = EXCLUDED.generated_at
                    """
                ),
                {"tenant_id": tenant_id, "generated_at": generated_at},
            )
        return len(materialized)

    def begin(self, tenant_id: str, run_id: str, started_at: datetime) -> bool:
        statement = text(
            """
            INSERT INTO recommendation_runs (run_id, tenant_id, status, started_at)
            VALUES (:run_id, :tenant_id, 'running', :started_at)
            ON CONFLICT (run_id) DO NOTHING
            RETURNING run_id
            """
        )
        with self.engine.begin() as connection:
            result = connection.execute(
                statement, {"run_id": run_id, "tenant_id": tenant_id, "started_at": started_at}
            )
            return result.scalar_one_or_none() is not None

    def succeed(self, tenant_id: str, run_id: str, row_count: int, finished_at: datetime) -> None:
        self._finish(tenant_id, run_id, "succeeded", row_count, None, finished_at)

    def fail(self, tenant_id: str, run_id: str, reason: str, finished_at: datetime) -> None:
        self._finish(tenant_id, run_id, "failed", 0, reason, finished_at)

    def _finish(
        self,
        tenant_id: str,
        run_id: str,
        status: str,
        row_count: int,
        error_message: str | None,
        finished_at: datetime,
    ) -> None:
        statement = text(
            """
            UPDATE recommendation_runs
            SET status = :status, row_count = :row_count,
                error_message = :error_message, finished_at = :finished_at
            WHERE run_id = :run_id AND tenant_id = :tenant_id AND status = 'running'
            """
        ).bindparams(bindparam("status"))
        values: dict[str, Any] = {
            "status": status,
            "row_count": row_count,
            "error_message": error_message,
            "finished_at": finished_at,
            "run_id": run_id,
            "tenant_id": tenant_id,
        }
        with self.engine.begin() as connection:
            result = connection.execute(statement, values)
            if result.rowcount != 1:
                raise RuntimeError(f"run {run_id} was not in running state")


def _recommendation_values(row: Recommendation) -> dict[str, object]:
    return {
        "tenant_id": row.tenant_id,
        "audience": row.audience.value if isinstance(row.audience, Audience) else row.audience,
        "subject_id": row.subject_id,
        "item_id": row.item_id,
        "rank": row.rank,
        "score": row.score,
        "generated_at": row.generated_at,
        "model_version": row.model_version,
    }
