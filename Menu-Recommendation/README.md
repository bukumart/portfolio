# Menu Recommendation Engine

A privacy-aware batch recommendation service for multi-location food-service businesses. It transforms normalized purchase events into deterministic, query-friendly recommendation snapshots for locations and pseudonymous customers.

The engine is intentionally independent of any point-of-sale vendor. Source-specific ingestion belongs upstream; this repository defines a stable event contract, recommendation policy, PostgreSQL serving model, command-line runner, and operational run ledger.

## Why this project exists

Restaurant operators often have transaction data but no reliable way to turn it into recommendations. Data can arrive from several channels, tenant boundaries must be respected, customers may be anonymous, products can become unavailable, and rerunning a failed batch must not duplicate or partially publish results.

This service addresses those concerns with explicit domain rules and narrow infrastructure boundaries. It produces:

- location recommendations for merchandising and ordering surfaces;
- customer recommendations when a privacy-safe customer key is available;
- ranked, versioned rows suitable for APIs and analytics;
- auditable run status and publication watermarks.

## Requirements and business rules

### Functional requirements

1. Read normalized purchase events for one or all active tenants over a configurable lookback window.
2. Build item signals independently for every location and pseudonymous customer.
3. Rank eligible items by order frequency, purchased quantity, and freshness.
4. Exclude tenant-controlled unavailable or unsuitable items.
5. Require a configurable minimum number of distinct orders before an item is eligible.
6. Publish a complete recommendation snapshot atomically and record its generation time and model version.
7. Record every run as running, succeeded, or failed and support an explicit idempotency key.

### Non-functional requirements

- **Isolation:** every read, score, write, and constraint is scoped by tenant.
- **Privacy:** the engine accepts an opaque `customer_key`; it does not store raw phone numbers, email addresses, or identity-linking logic.
- **Determinism:** an identical event set, cutoff, and configuration produces the same ordering.
- **Reliability:** publication is transactional, empty valid snapshots remove stale recommendations, and failures are visible in the run ledger.
- **Security:** SQL values are bound parameters and credentials are supplied only through the environment.
- **Maintainability:** business logic has no database or orchestration dependency and is covered by unit tests.
- **Portability:** any scheduler can invoke the CLI; no scheduler-specific code is embedded in the domain.
- **Scalability:** database reads stream in batches; the ports permit replacement with warehouse, object-store, or distributed-compute adapters.

### Scoring policy

For every `(tenant, audience, subject, item)` group, the engine derives:

| Signal | Definition | Default weight |
|---|---|---:|
| Frequency | Distinct orders, min-max normalized within the subject | 0.45 |
| Quantity | Units purchased, min-max normalized within the subject | 0.35 |
| Freshness | Exponential decay with a 30-day time constant | 0.20 |

The final score is the weighted sum, bounded to `[0, 1]`. Equal scores are ordered by item ID for reproducible output. Revenue is accumulated as an analytical signal but deliberately excluded from ranking so expensive products do not automatically appear more preferable.

Additional rules:

- events at or after the exclusive run cutoff are not read;
- defensive domain logic also ignores events later than the cutoff;
- zero/negative quantities and negative monetary values are rejected;
- anonymous events contribute to location results but not customer results;
- an excluded item is removed from every audience for that tenant;
- fewer than `minimum_events` distinct orders makes an item ineligible;
- fewer than `top_k` eligible items produces a shorter result, never fabricated fallback items.

## Architecture

The code follows ports and adapters with a functional-core/imperative-shell style.

```mermaid
flowchart LR
    U["Upstream POS or commerce systems"] --> N["Vendor-neutral event normalization"]
    N --> E[("purchase_events")]
    S["Scheduler or operator"] --> C["CLI"]
    C --> A["GenerateRecommendations use case"]
    A --> P["TransactionSource port"]
    P --> E
    A --> D["Pure domain scoring"]
    D --> A
    A --> K["RecommendationSink port"]
    K --> R[("recommendation_snapshots")]
    A --> L["RunLedger port"]
    L --> G[("recommendation_runs")]
```

The application service depends only on protocols. `PostgresStore` implements the source, sink, and ledger ports, while tests use an in-memory fake. This separation keeps scoring testable and allows independent evolution of storage and orchestration.

### Data flow

1. An upstream ingestion process maps vendor data into `purchase_events` and creates a privacy-safe `customer_key` before data reaches this service.
2. The CLI selects one tenant or enumerates active tenants.
3. The run ledger claims the idempotency key.
4. Events within `[as_of - lookback, as_of)` and active exclusions are loaded.
5. The domain aggregates and ranks location and customer candidates.
6. Within one database transaction, the old tenant snapshot is replaced and its watermark advances.
7. The ledger records the published row count or a bounded failure message.

## Project structure

```text
.
├── .github/workflows/ci.yml       # Lint, format, type, and test gate
├── examples/seed.sql              # Minimal local demonstration data
├── migrations/001_initial.sql     # PostgreSQL schema and constraints
├── src/menu_recommender/
│   ├── application/
│   │   ├── ports.py               # Storage boundary protocols
│   │   └── service.py             # End-to-end generation use case
│   ├── domain/
│   │   ├── models.py              # Validated immutable entities
│   │   └── scoring.py             # Deterministic ranking policy
│   ├── infrastructure/
│   │   └── postgres.py            # Streaming reads, atomic writes, run ledger
│   ├── cli.py                     # Scheduler-neutral command interface
│   └── config.py                  # Validated environment settings
├── tests/                         # Domain, service, and configuration tests
├── compose.yaml                   # Local PostgreSQL environment
├── Dockerfile                     # Non-root production image
└── pyproject.toml                 # Package and quality-tool configuration
```

## Module responsibilities

- **`domain.models`** defines purchase events, audiences, and versioned recommendation rows. Validation happens at construction so invalid data cannot silently enter scoring.
- **`domain.scoring`** owns aggregation, eligibility, normalization, decay, ranking, and deterministic tie-breaking. It performs no I/O.
- **`application.ports`** describes the minimum capabilities expected from event sources, publishers, and run ledgers.
- **`application.service`** controls the time window, two audiences, idempotency claim, atomic publication call, and success/failure lifecycle.
- **`infrastructure.postgres`** maps relational rows to domain objects, streams large results, binds query parameters, and replaces tenant snapshots transactionally.
- **`config`** validates environment input at process startup.
- **`cli`** assembles dependencies and exposes the use case to schedulers and operators.

## Quick start

Requirements: Python 3.11+ and PostgreSQL 16+ (or Docker with Compose).

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
docker compose up -d postgres
psql postgresql://recommendations:local-only@localhost:5432/recommendations \
  -f examples/seed.sql
export MENU_REC_DATABASE_URL='postgresql+psycopg://recommendations:local-only@localhost:5432/recommendations'
menu-recommender generate --tenant demo --run-id demo-2026-01
```

The container initializes `migrations/001_initial.sql` only for a new volume. For an existing database, apply migrations using the deployment platform's migration job.

Inspect results:

```sql
SELECT audience, subject_id, item_id, rank, round(score::numeric, 4) AS score
FROM recommendation_snapshots
WHERE tenant_id = 'demo'
ORDER BY audience, subject_id, rank;
```

## Configuration

| Environment variable | Required | Default | Meaning |
|---|---:|---:|---|
| `MENU_REC_DATABASE_URL` | yes | — | SQLAlchemy PostgreSQL URL; inject from a secret manager |
| `MENU_REC_LOOKBACK_DAYS` | no | `90` | Behavioral observation window |
| `MENU_REC_TOP_K` | no | `5` | Maximum items per subject |
| `MENU_REC_MINIMUM_EVENTS` | no | `2` | Minimum distinct orders per item |
| `MENU_REC_BATCH_SIZE` | no | `5000` | Streaming fetch batch size |

All numeric settings must be positive integers. Use separate least-privilege database roles in production: read access to event/control tables and controlled write access to recommendation/run tables.

## Running quality checks

```bash
ruff check .
ruff format --check .
mypy src
pytest
```

Tests cover validation, minimum support, exclusions, anonymous behavior, future timestamps, deterministic ties, dual-audience publication, duplicate run IDs, and failure recording. Database integration tests should be added in deployments that customize the schema or adapter.

## Production operations

- Run one tenant per isolated scheduler task when workloads vary substantially; use `--run-id` as the scheduler's stable retry key.
- Alert on failed or long-running rows in `recommendation_runs`, stale `recommendation_watermarks`, event ingestion lag, empty snapshots, and unusual recommendation-count changes.
- Keep the application clock in UTC and pass an explicit `--as-of` during replay.
- Hash or tokenize customer identifiers upstream with tenant-specific key material. Never place direct identifiers in `customer_key`.
- Back up the serving tables and apply schema changes through reviewed, forward-only migrations.
- Load-test representative large tenants. The current domain implementation materializes one tenant window in memory; partitioning is the intended next scale boundary.

## Risks and edge cases

| Risk or edge case | Current handling | Further mitigation |
|---|---|---|
| Sparse or new subjects | Returns fewer than `top_k` results | Add a separately governed popularity fallback |
| Catalog deletion or stock changes | Tenant exclusion table | Integrate a real-time availability filter at serving time |
| Duplicate source events | Composite event primary key | Define an upstream correction/change-data-capture policy |
| Refunds and returns | Negative values are rejected | Model signed event types and net them with explicit rules |
| Seasonal preference drift | 90-day window plus freshness decay | Evaluate per-category windows and offline metrics |
| Tenant with very high volume | Streaming database read | Partition computation by tenant/subject or add a Spark adapter |
| Concurrent different run IDs | Last committing snapshot wins | Add a tenant advisory lock or cutoff compare-and-swap |
| Stale run left as `running` | Visible in ledger | Add lease expiry and a recovery job |
| Cold-start customers | No customer result | Blend privacy-safe segment or location popularity |
| Popularity feedback loops | Behavioral ranking can reinforce exposure | Add exploration, diversity, caps, and exposure-aware evaluation |

## Roadmap

1. Add catalog/category constraints, diversity re-ranking, and an optional popularity fallback.
2. Introduce offline evaluation (precision@k, recall@k, coverage, novelty) with time-based validation and model promotion gates.
3. Add PostgreSQL advisory locks, run leases, OpenTelemetry metrics/traces, and structured logging.
4. Support incremental aggregates to avoid rescanning full windows and add a distributed adapter for very large tenants.
5. Publish recommendations through a cached API with real-time inventory filtering.
6. Add data-quality contracts for freshness, uniqueness, tenant leakage, and referential integrity.
7. Add deletion propagation and retention automation for privacy compliance.

## Contributing

Create a focused change, include tests for business behavior, and run all quality checks before opening a pull request. Changes to ranking policy must update `MODEL_VERSION` and document their evaluation evidence.

## License

Licensed under the [MIT License](LICENSE).
