# Tenant Analytics Pipeline

A secure, metadata-driven reference implementation for consolidating multi-tenant operational events into trustworthy daily analytics. The package separates business policy from source systems, storage engines, and schedulers so that each integration can evolve independently.

## Problem statement

Operational events are commonly distributed across tenant-specific databases and services. Analytics consumers need consistent identities, bounded incremental processing, reproducible aggregations, and reliable publication without coupling transformation rules to credentials, SQL dialects, or an orchestration platform.

This project provides a small production-oriented core for that problem. It discovers eligible tenants through a catalog port, reads a bounded event window, validates ownership and time boundaries, deduplicates events, aggregates daily measures, performs idempotent upserts, and advances a durable watermark only after a successful write.

## Requirements

### Functional requirements

- Process only active, uniquely identified tenants.
- Extract events using a half-open incremental window: `[start, end)`.
- Reprocess a configurable lookback interval to capture late-arriving events.
- Reject events that do not belong to the tenant currently being processed.
- Deduplicate source events by tenant and event identifier.
- Aggregate event count and monetary value by tenant, UTC date, and category.
- Publish results using stable natural keys and upsert semantics.
- Persist a per-pipeline watermark after the metrics write succeeds.
- Allow source, catalog, target, and checkpoint implementations to be replaced independently.

### Non-functional requirements

- **Security:** no embedded credentials, private endpoints, personal data, or raw authentication payloads.
- **Reliability:** deterministic output, idempotent writes, transactional local storage, and monotonic checkpoints.
- **Maintainability:** typed ports, immutable domain models, dependency-free business logic, and explicit layer boundaries.
- **Testability:** in-memory adapters and a local SQLite adapter require no external infrastructure.
- **Portability:** Python 3.11+, standard-library runtime, and scheduler-neutral entry points.
- **Observability:** every run returns its time window and tenant, extraction, and write counts.
- **Scalability:** adapters may implement streaming, partitioning, concurrency, or bulk loading without changing domain policy.

### Business rules

1. Inactive tenants never contribute metrics.
2. Active tenant identifiers must be unique; ambiguity fails the run.
3. Timestamps must be timezone-aware and are normalized to UTC.
4. Events outside the run window or assigned to another tenant are ignored.
5. Duplicate event identifiers are counted once per tenant and run.
6. Daily metrics use `(tenant_id, metric_date, category)` as their natural key.
7. A checkpoint cannot move backwards and is saved only after the target write completes.

## Architecture

The implementation follows Hexagonal Architecture (Ports and Adapters), with a functional core and imperative shell.

```mermaid
flowchart LR
    Scheduler["Scheduler or CLI"] --> UseCase["Pipeline use case"]
    Catalog["Tenant catalog adapter"] --> UseCase
    Source["Operational event adapter"] --> UseCase
    UseCase --> Policy["Domain validation and aggregation"]
    Policy --> Store["Metric store port"]
    UseCase --> Checkpoint["Checkpoint port"]
    Store --> Warehouse["SQLite / warehouse / lakehouse"]
    Checkpoint --> Metadata["Durable metadata store"]
```

### Data flow

1. Resolve the UTC run boundary and the previous watermark.
2. Apply the configured lookback to form a bounded extraction window.
3. Select active tenants and reject duplicate identities.
4. Read tenant events through the source port.
5. Enforce tenant ownership and the half-open time boundary.
6. Deduplicate and aggregate records with pure domain functions.
7. Upsert metrics and then commit the new watermark.
8. Return run statistics for logs, metrics, or scheduler metadata.

## Project structure

```text
src/tenant_analytics/
├── domain/                 # Immutable models and business policies
├── application/            # Ports and the pipeline use case
├── infrastructure/         # In-memory and SQLite adapters
└── cli.py                  # Local executable composition root
tests/                      # Unit and adapter tests
pyproject.toml              # Packaging and quality-tool configuration
```

### Module guide

- `domain.models` defines tenant, source-event, and daily-metric contracts.
- `domain.policies` owns tenant eligibility, deduplication, and daily aggregation.
- `application.ports` describes the catalog, event source, metric store, and checkpoint interfaces.
- `application.pipeline` coordinates one incremental run without depending on infrastructure.
- `infrastructure.memory` supplies deterministic test and development adapters.
- `infrastructure.sqlite` supplies transactional local metric and checkpoint persistence.
- `cli` is an intentionally small composition root and runnable example.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
tenant-analytics --database analytics.db
pytest
# The suite also runs without optional dependencies:
python -m unittest discover -s tests
```

The example writes one synthetic event. Real deployments should implement `TenantCatalog` and `EventSource` for approved systems and inject a production warehouse adapter. Secrets belong in the scheduler's secret backend or a managed secret store, never in repository files or event attributes.

## Testing and quality

```bash
pytest --cov=tenant_analytics --cov-report=term-missing
ruff check .
mypy src
```

Tests cover eligibility, duplicate tenants, timezone validation, event deduplication, window boundaries, inactive tenants, repeat-run idempotency, SQLite upserts, and checkpoint persistence.

## Risks and edge cases

- **Late or corrected events:** size the lookback for the source SLA; use partition replacement when corrections can remove records.
- **Partial failure:** production stores should atomically commit metrics and checkpoints or use a run ledger/outbox when they reside in different systems.
- **Large tenants:** stream pages rather than materializing all events; enforce per-tenant concurrency and backpressure.
- **Schema drift:** validate adapter payloads against versioned contracts and quarantine incompatible records.
- **Duplicate semantics:** if upstream identifiers are unstable, define a canonical event fingerprint and record collision metrics.
- **Timezone boundaries:** retain UTC internally and apply business timezones only in explicitly versioned reporting policies.
- **Tenant isolation:** use least-privilege credentials, parameterized queries, allowlisted source keys, and per-tenant audit logs.
- **Sensitive data:** minimize fields before extraction; tokenize identifiers and never persist secrets or one-time authentication values.
- **Empty runs:** a successful empty result may advance the watermark; production monitoring should distinguish this from an unexpectedly silent source.

## Deployment guidance

- Build an immutable wheel or container and pin the resolved dependency set.
- Run migrations before application rollout and back up checkpoint metadata.
- Emit structured logs with a run ID, window, tenant, row counts, latency, and sanitized error class.
- Track freshness, completeness, duplicate rate, quarantine rate, and source-to-target reconciliation.
- Configure bounded retries with exponential backoff and a dead-letter/quarantine path for malformed events.
- Separate source read identities from target write identities and rotate credentials centrally.

## Roadmap

- Add PostgreSQL and object-storage adapters with atomic partition publication.
- Introduce a run ledger, data-quality assertions, reconciliation reports, and OpenTelemetry signals.
- Add contract tests for adapters and property-based tests for aggregation invariants.
- Support streaming batches to cap memory and isolate failures by tenant.
- Provide optional Airflow, Dagster, and Kubernetes job examples outside the domain package.
- Add schema versioning, quarantine workflows, backfill commands, and retention policies.

## License

Distributed under the MIT License. See [LICENSE](LICENSE).
