"""Operator-facing command line entry point."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Annotated

import typer
from sqlalchemy import create_engine

from menu_recommender.application.service import GenerateRecommendations
from menu_recommender.config import Settings
from menu_recommender.infrastructure.postgres import PostgresStore

app = typer.Typer(no_args_is_help=True, pretty_exceptions_show_locals=False)


@app.command()
def generate(
    tenant: Annotated[
        str | None, typer.Option(help="Tenant ID; omit to process all active tenants.")
    ] = None,
    as_of: Annotated[
        datetime | None, typer.Option(help="UTC cutoff in ISO-8601 format; defaults to now.")
    ] = None,
    run_id: Annotated[
        str | None, typer.Option(help="Idempotency key; only valid with a single tenant.")
    ] = None,
) -> None:
    """Generate and atomically publish recommendation snapshots."""
    if run_id and tenant is None:
        raise typer.BadParameter("--run-id requires --tenant")
    settings = Settings.from_env()
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    store = PostgresStore(engine, batch_size=settings.batch_size)
    service = GenerateRecommendations(
        store,
        store,
        store,
        lookback_days=settings.lookback_days,
        top_k=settings.top_k,
        minimum_events=settings.minimum_events,
    )
    cutoff = as_of or datetime.now(UTC)
    if cutoff.tzinfo is None:
        cutoff = cutoff.replace(tzinfo=UTC)
    tenants = [tenant] if tenant else list(store.active_tenants())
    summaries = [service.execute(item, cutoff, run_id) for item in tenants]
    typer.echo(json.dumps([asdict(summary) for summary in summaries], default=str))


if __name__ == "__main__":
    app()
