# MetricForge

MetricForge is a contract-driven analytics pipeline that converts multi-tenant operational events into trustworthy daily business metrics. It provides a small production-oriented core, explicit data-quality rules, deterministic time windows, and an atomic reference warehouse implementation.

The project is intentionally vendor-neutral. CSV and SQLite adapters make local evaluation simple, while ports isolate the domain from production sources, warehouses, and orchestrators.

## Problem statement

Operational data is commonly fragmented across products, tenants, and storage systems. Calculating metrics directly from those systems leads to inconsistent definitions, expensive reporting queries, fragile scheduled scripts, and weak recovery behavior. MetricForge establishes one canonical event contract and a controlled publication path for reusable analytical metrics.

## Requirements

### Functional requirements

- Ingest bounded batches of canonical events from replaceable source adapters.
- Isolate every metric by tenant and UTC calendar day.
- Calculate gross revenue, refunds, net revenue, completed orders, distinct active users, and average order value.
- Deduplicate replayed events by stable event ID and reject conflicting payloads.
- Validate event shape, timezone, monetary values, and run-window membership.
- Publish metric points idempotently and advance the processing checkpoint in the same transaction.
- Support historical backfills using explicit half-open intervals: `[start, end)`.
- Expose a command-line interface and an optional Airflow integration.

### Non-functional requirements

- **Correctness:** decimal arithmetic for money, UTC normalization, deterministic aggregation, and atomic publication.
- **Reliability:** idempotent upsert, bounded retries at the orchestrator, duplicate quality gates, and stale-run protection.
- **Maintainability:** typed domain models, dependency inversion, small modules, and tests at domain and adapter boundaries.
- **Portability:** a dependency-free runtime core on Python 3.11+ with optional integrations.
- **Security:** no embedded secrets or endpoints; deployment configuration is supplied through environment variables or platform secret stores.
- **Observability:** run IDs, structured logging context, row counts, checkpoints, and explicit failure types.
- **Scalability:** streaming source protocol and replaceable warehouse adapter; production deployments can push aggregation into a columnar warehouse.

### Business rules

1. A completed order contributes its non-negative amount to gross revenue and increments order count.
2. A refund contributes its non-negative amount to refund value; net revenue is gross revenue minus refunds and may be negative.
3. Active users are distinct by `user_id` within a tenant and UTC day.
4. Average order value is gross revenue divided by completed order count; it is zero when no orders exist.
5. Events at the window start are included and events at the window end are excluded.
6. Identical event IDs with identical payloads are safe replays. Identical IDs with different payloads invalidate the batch.
7. A batch is not published when its duplicate ratio exceeds the configured quality threshold.
8. An older run window cannot replace a newer published checkpoint.

## Architecture

```mermaid
flowchart LR
    S["Source adapters<br/>CSV / stream / database"] --> C["Canonical event contract"]
    C --> P["Pipeline use case"]
    P --> Q["Validation and quality gates"]
    Q --> A["Pure daily aggregation"]
    A --> R["Metrics repository port"]
    R --> W["SQLite reference warehouse<br/>or production adapter"]
    O["CLI / Airflow / other orchestrator"] --> P
    W --> B["BI and analytics consumers"]
```

The design follows hexagonal architecture. Domain rules have no infrastructure dependencies. `EventSource` and `MetricsRepository` are ports; CSV, SQLite, and Airflow are adapters. The application service coordinates the workflow without knowing storage details.

### Data flow

1. The orchestrator supplies an explicit UTC interval and optional run ID.
2. A source adapter maps source records to immutable canonical events.
3. The pipeline validates interval membership and event-ID consistency.
4. A duplicate-ratio quality gate prevents suspicious batches from publishing.
5. The domain function groups events by tenant and UTC date and calculates metrics with `Decimal`.
6. The repository upserts metric points and advances the checkpoint atomically.
7. Downstream consumers read a stable table keyed by tenant, date, and metric name.

## Project structure

```text
.
├── examples/events.csv                 # Synthetic input contract example
├── orchestration/airflow_daily.py      # Optional scheduling adapter
├── src/metricforge/
│   ├── application/pipeline.py         # End-to-end use case and quality gate
│   ├── domain/aggregation.py            # Pure business metric calculations
│   ├── domain/models.py                 # Immutable events, windows, and results
│   ├── adapters/csv_source.py           # Strict CSV ingestion adapter
│   ├── adapters/sqlite_repository.py    # Transactional reference warehouse
│   ├── ports.py                         # Source and repository protocols
│   ├── config.py                        # Environment configuration
│   └── cli.py                           # Operational command-line entry point
├── tests/                               # Unit and adapter integration tests
├── pyproject.toml                       # Package and quality-tool configuration
└── LICENSE
```

## Event contract

| Field | Required | Description |
|---|---:|---|
| `event_id` | yes | Globally stable idempotency key |
| `tenant_id` | yes | Logical data-isolation key |
| `occurred_at` | yes | ISO 8601 timestamp with an explicit offset |
| `kind` | yes | `order_completed`, `order_refunded`, or `user_active` |
| `amount` | no | Non-negative decimal amount; defaults to zero |
| `user_id` | for activity | Stable user identifier |
| `dimensions` | no | JSON object reserved for adapter-specific slicing |

Additive schema evolution is recommended. Producers must not silently change the meaning of an existing field or reuse an event ID for a correction; corrections should be represented as new compensating events.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'

metricforge migrate --database local.db
metricforge run \
  --source examples/events.csv \
  --database local.db \
  --start 2026-01-15T00:00:00+00:00 \
  --end 2026-01-16T00:00:00+00:00 \
  --run-id local-demo
```

Inspect the generated metrics:

```bash
sqlite3 local.db \
  "SELECT tenant_id, metric_date, metric_name, value FROM daily_metrics ORDER BY 1,2,3;"
```

### Configuration

| Environment variable | Default | Purpose |
|---|---|---|
| `METRICFORGE_WAREHOUSE` | `metricforge.db` | SQLite warehouse path |
| `METRICFORGE_MAX_DUPLICATE_RATIO` | `0.05` | Maximum duplicate fraction accepted per batch |

Production secrets belong in the orchestrator's secret backend. Do not place credentials in environment files committed to source control.

## Development

```bash
python -m pytest
ruff check .
mypy src
```

The suite covers monetary calculations, distinct users, zero-denominator behavior, UTC interval boundaries, contract failures, replay handling, quality gates, idempotent publication, and stale-run protection.

## Deployment guidance

- Build an immutable image and pin the optional integration dependencies in the deployment lock file.
- Use Airflow data intervals or an equivalent scheduler-supplied interval; do not derive production windows from wall-clock time inside a job.
- Replace SQLite with a warehouse adapter for concurrent or high-volume workloads. Preserve the same uniqueness key and transactional checkpoint semantics.
- Partition source reads and warehouse tables by event/metric date, then cap concurrency to protect transactional systems.
- Emit run duration, source rows, unique rows, duplicate count, output rows, rejected rows, freshness, and checkpoint lag to the monitoring platform.
- Route permanent contract failures to a quarantine workflow; retry only transient infrastructure failures.

## Risks and edge cases

| Risk | Current behavior | Production extension |
|---|---|---|
| Late events | Re-run the affected explicit window | Add a configurable lookback and freshness policy |
| Source corrections | Conflicting event IDs fail the batch | Adopt versioned events or compensating events |
| Refund exceeds same-day sales | Net revenue may be negative | Reconcile against original order across dates |
| Currency mixing | Contract assumes one reporting currency per tenant | Add currency and governed FX conversion |
| Tenant timezone reporting | UTC day is canonical | Add a tenant calendar dimension without changing raw time |
| Empty batch | Publishes the checkpoint with no metric rows | Add source-freshness gates where silence is unexpected |
| SQLite write concurrency | Serialized with a busy timeout | Use a transactional cloud warehouse |
| High-cardinality dimensions | Dimensions are retained but not aggregated | Govern approved dimensions and cardinality limits |

## Roadmap

1. Add Kafka, object-storage, and database source adapters with schema-registry integration.
2. Add PostgreSQL and columnar-warehouse repositories with staging-table merge semantics.
3. Introduce metric-definition versioning, ownership, lineage, and a semantic catalog.
4. Add tenant-local calendars, currencies, and configurable dimension allowlists.
5. Add quarantine storage, reconciliation checks, anomaly detection, and freshness SLAs.
6. Publish OpenTelemetry traces and Prometheus-compatible operational metrics.
7. Add CI for tests, typing, linting, dependency review, secret scanning, and container provenance.

## Contributing

Open an issue describing the contract or behavior change before introducing a new event type or changing metric semantics. Include tests, migration impact, backfill strategy, and documentation with each change.

## License

MetricForge is available under the MIT License.
