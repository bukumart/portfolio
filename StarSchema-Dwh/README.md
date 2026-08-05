# Tenant Analytics Warehouse

A configuration-driven reference pipeline that consolidates tenant-isolated commerce data into a conformed dimensional warehouse. It provides deterministic incremental loading, explicit data contracts, tenant-safe surrogate-key resolution, daily sales aggregates, run auditing, and a portable local environment with no private dependencies.

## Why this project exists

Transactional platforms commonly isolate each customer or business unit while analytics requires consistent definitions across all of them. Local identifiers can collide, source records can arrive late, reruns can duplicate measures, and schema drift can silently damage reports. This project defines a small but production-oriented foundation for solving those problems without coupling business logic to a particular source platform.

## Requirements analysis

### Functional requirements

- Ingest tenant, outlet, item, and sales-event contracts from an interchangeable source adapter.
- Preserve tenant boundaries by resolving local entity keys together with the tenant key.
- Load conformed dimensions before dependent facts.
- Exclude voided transactions and validate quantities, amounts, timestamps, and statuses.
- Deduplicate sales by immutable event ID and rebuild affected daily aggregates deterministically.
- Resume incrementally from a persisted high watermark while re-reading a configurable late-arrival window.
- Record the state, row count, timestamps, and failure message of every pipeline run.
- Expose both a command-line entry point and an optional Airflow DAG.

### Non-functional requirements

- **Correctness:** atomic database transactions, foreign keys, uniqueness constraints, and repeatable reruns.
- **Maintainability:** dependency inversion, typed domain objects, small modules, and versioned DDL.
- **Portability:** Python standard-library runtime and SQLite reference implementation.
- **Security:** no embedded credentials; environment or external secret management owns deployment secrets.
- **Observability:** durable run audit and per-stream watermark state.
- **Scalability:** adapters can be replaced independently with CDC/object-storage sources and a cloud warehouse.
- **Testability:** domain rules and the full load path run without external services.

### Business rules

1. Source keys are unique only within a tenant, except the globally unique sales event ID.
2. Only `completed` sales contribute to analytical measures; `voided` events are ignored.
3. Quantity must be positive. Gross and discount amounts cannot be negative, and discount cannot exceed gross.
4. Net amount equals gross amount minus discount amount.
5. A fact must resolve its tenant, outlet, and item; unresolved references fail the run instead of creating an “unknown” record silently.
6. The daily fact grain is business date × tenant × outlet × item.
7. Watermarks advance only inside a successful sales transaction. The overlap window protects against late updates.
8. Reprocessing an event ID updates its canonical staged record and cannot increase the order count.

## Architecture

The implementation uses ports and adapters with an application service coordinating domain-safe operations. Source and warehouse technologies remain outside the domain model.

```mermaid
flowchart LR
    S["Source adapter\nCSV reference / API / CDC"] --> C["Validated domain contracts"]
    C --> P["WarehousePipeline\nload order and recovery"]
    P --> W["Warehouse port"]
    W --> D["Dimensions"]
    W --> E["Deduplicated event staging"]
    E --> F["Daily sales fact"]
    W --> O["Run audit and watermarks"]
    A["CLI or Airflow"] --> P
```

This design deliberately separates extraction, validation, orchestration, and persistence. SQLite is the executable reference adapter, not an architectural constraint.

### Data flow

1. The CLI reads validated TOML configuration and creates adapters.
2. The pipeline applies idempotent schema migrations and starts an audit record.
3. Master data is parsed into typed contracts and upserted into conformed dimensions.
4. The sales watermark is shifted backward by `lookback_days`; the source returns records in that overlap.
5. Contracts reject malformed records before loading. Completed events resolve composite tenant keys and upsert by event ID.
6. Daily aggregates for affected dates are deleted and rebuilt from canonical staging in one transaction.
7. The transaction advances the watermark; the run is then marked succeeded. Any exception marks it failed and is re-raised.

## Project structure

```text
.
├── config/example.toml                 # Safe, portable runtime configuration
├── examples/source/                    # Synthetic input data
├── migrations/001_initial.sql          # Dimensional model and operational metadata
├── orchestration/airflow_dag.py        # Optional scheduler adapter
├── src/tenant_warehouse/
│   ├── adapters/
│   │   ├── csv_source.py               # Reference source implementation
│   │   └── sqlite_warehouse.py         # Transactional warehouse implementation
│   ├── cli.py                          # Composition root and CLI
│   ├── config.py                       # Typed TOML configuration
│   ├── domain.py                       # Contracts and business invariants
│   ├── pipeline.py                     # Incremental application workflow
│   └── ports.py                        # Source and warehouse interfaces
├── tests/                              # Contract and integration tests
└── pyproject.toml                      # Packaging and quality-tool configuration
```

## Warehouse model

| Relation | Grain | Purpose |
|---|---|---|
| `dim_tenant` | One external tenant | Conformed tenant identity |
| `dim_outlet` | Tenant × outlet source key | Tenant-safe operating location |
| `dim_item` | Tenant × item source key | Tenant-safe sellable item |
| `dim_date` | Calendar date | Shared reporting date |
| `stg_sale_event` | Sales event ID | Canonical deduplication and replay layer |
| `fact_sales_daily` | Date × tenant × outlet × item | Order, quantity, gross, discount, and net metrics |
| `pipeline_watermark` | Data stream | Incremental high-watermark state |
| `pipeline_run` | Pipeline execution | Operational audit trail |

## Quick start

Python 3.11 or newer is required.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
tenant-warehouse --config config/example.toml
```

Inspect the result:

```bash
sqlite3 warehouse.db \
  "SELECT date_key, order_count, quantity, net_amount FROM fact_sales_daily;"
```

Rerun the command to verify idempotency. The fact values remain unchanged and a new successful row appears in `pipeline_run`.

## Input contracts

The reference adapter expects four UTF-8 CSV files: `tenants.csv`, `outlets.csv`, `items.csv`, and `sales.csv`. Headers and synthetic examples are available in `examples/source`. Timestamps must be ISO 8601; timestamps without an offset are interpreted as UTC. Monetary values use decimal parsing rather than binary floating point.

For production ingestion, implement the `Source` protocol in `ports.py`. A database, API, object-store, or CDC adapter should map its native records to the same domain contracts and apply source-side filtering for `changed_since`.

## Airflow deployment

Install the `airflow` extra, publish the package to the worker environment, deploy `orchestration/airflow_dag.py`, and set `WAREHOUSE_CONFIG` to an absolute configuration path. `WAREHOUSE_SCHEDULE` may override the default UTC schedule. Store database credentials in an Airflow connection or secrets backend when adding a non-SQLite adapter; never place credentials in the DAG or TOML committed to source control.

## Quality checks

```bash
python -m pip install -e '.[dev]'
pytest
ruff check .
mypy
```

Tests cover monetary invariants, status validation, configuration validation, fact aggregation, rerun idempotency, void exclusion, and failed-run auditing.

## Risks and edge cases

- **Late or corrected events:** handled within the overlap window; events older than that window require an explicit backfill command in a production adapter.
- **Deletes:** the reference contract has no tombstone. Production CDC integrations should model delete/void events explicitly.
- **Timezone semantics:** input is normalized to UTC. Businesses that report by local trading day should add a tenant timezone and derive `business_date` using it.
- **Dimension history:** dimensions use Type 1 updates. Slowly changing attributes such as outlet region may require Type 2 effective dating.
- **Concurrent runs:** SQLite is intended for local validation. A production warehouse should add an orchestrator concurrency limit or advisory lock.
- **Large date replays:** date-level rebuilds are simple and correct, but partition overwrite or `MERGE` is more efficient at scale.
- **Schema drift:** CSV headers fail through missing required fields, but production adapters should add schema-version compatibility and quarantine.
- **Currency:** facts assume one configured reporting currency. Multi-currency deployments need transaction currency, FX-rate dimensions, and conversion policy.

## Production evolution

Recommended next increments are a PostgreSQL or cloud-warehouse adapter with connection pooling and bulk loading; object-storage landing with immutable batches; dead-letter quarantine and row-level quality metrics; OpenTelemetry logs and freshness SLOs; tenant-timezone business calendars; SCD Type 2 dimensions; declarative transformations with dbt; partition-level backfills; and CI using an ephemeral database for migration and referential-integrity tests.

At higher volume, replace file polling with CDC and use a medallion-style landing layer. Keep the published domain contracts and ports stable so infrastructure can evolve without rewriting business rules.

## License

Licensed under the [MIT License](LICENSE).
