# Risk Signal Pipeline

Risk Signal Pipeline is a vendor-neutral batch analytics service that converts normalized
transaction events into explainable operational-risk indicators. It highlights patterns for
human investigation; it does **not** label people or transactions as fraudulent.

## Requirements analysis

### Functional requirements

- Ingest sales, removal, cancellation, void, and non-sale events from one or more tenants.
- Process an explicit half-open time window (`start <= event < end`).
- Aggregate branch-day financial and session indicators.
- Attribute removal activity to an actor when an identifier is available.
- Atomically replace deterministic daily and actor-level records for a processing window.
- Score signals with configurable rules and retain reason codes for auditability.
- Reject malformed or conflicting events instead of silently corrupting aggregates.

### Non-functional requirements

- Source-system independence through ports and adapters.
- Deterministic calculations using `Decimal` for money and UTC normalization for timestamps.
- Re-runnable writes, transactional persistence, typed domain objects, and testable pure logic.
- No credentials or personal profile enrichment in the analytics core.
- Observability-ready run summaries and explicit failures suitable for an orchestrator.
- Python 3.11+ with no mandatory runtime dependencies.

### Business rules

- Amounts are non-negative; the event kind supplies their business meaning.
- Duplicate event IDs are accepted only when their complete payloads match.
- Ratios are suppressed below a configurable minimum sales denominator.
- The exception ratio is `(removals + cancellations + voids + non-sales) / gross sales`.
- Session indicators use completed sale events with a non-negative session duration.
- Scores are bounded from 0 to 100 and always accompanied by machine-readable reasons.
- Signals are investigation leads, never automated findings of wrongdoing.

### Risks and edge cases

| Risk | Handling |
|---|---|
| Duplicate delivery | Event-ID deduplication and idempotent output keys |
| Conflicting duplicates | Fail-fast validation |
| Zero or very low sales | Ratio suppressed to prevent unstable alerts |
| Naive/local timestamps | Rejected; aware timestamps normalized to UTC |
| Missing actor | Included in daily totals, omitted from actor attribution |
| Late or removed events | Re-run the affected window; atomic replacement removes stale signals |
| Personally identifiable data | Core accepts opaque actor IDs only |
| Rule drift | Immutable, validated policy configuration |
| False positives | Explainable reason codes and mandatory human review |

## Architecture

The design follows hexagonal architecture: domain calculations depend only on domain types;
input and persistence technologies are adapters behind small protocols.

```mermaid
flowchart LR
  A["Source adapter<br/>CSV, stream, or warehouse"] --> B["Validated events"]
  B --> C["Pure aggregation engine"]
  P["Versioned risk policy"] --> C
  C --> D["Daily signals"]
  C --> E["Actor signals"]
  D --> F["Signal store adapter"]
  E --> F
  F --> G["Dashboard, alerting, or case management"]
```

The included CSV and SQLite adapters make the repository runnable. Production deployments can
add a warehouse, object-store, or streaming adapter without changing business logic. Scheduling
belongs outside the service (for example, a workflow orchestrator invoking the CLI with a fixed
data interval), avoiding hidden cross-job timing dependencies.

## Project structure

```text
src/risk_signal/
├── domain.py             # Validated events and output records
├── policy.py             # Configurable risk thresholds
├── engine.py             # Pure aggregation and explainable scoring
├── ports.py              # Source and store contracts
├── application.py        # End-to-end use case
├── cli.py                # Batch command-line interface
└── adapters/
    ├── csv_source.py     # Portable normalized-event ingestion
    └── sqlite_store.py   # Transactional idempotent persistence
tests/                    # Unit and integration tests
examples/events.csv       # Non-sensitive demonstration data
```

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
risk-signals \
  --input examples/events.csv \
  --output output/signals.db \
  --start 2026-01-01T00:00:00+00:00 \
  --end 2026-02-01T00:00:00+00:00
python -m unittest discover -s tests
```

The output directory is created when needed. Input CSV columns are `event_id`, `tenant_id`,
`location_id`, `occurred_at`, `kind`, `amount`, `actor_id`, and `session_seconds`.
The last two columns are optional values but their headers are required. `kind` must be one of
`sale`, `removal`, `cancellation`, `void`, or `non_sale`.

## Production deployment guidance

- Land source-specific data in a documented canonical event contract; keep proprietary schemas
  and status mappings in separately owned ingestion adapters.
- Run on immutable intervals and record input watermark, policy version, row counts, duration,
  and error counts in an audit table.
- Place credentials in a secrets manager and apply tenant-scoped least privilege.
- Encrypt data in transit and at rest; define retention and access controls for actor signals.
- Add dead-letter handling and reconciliation checks for high-volume ingestion.
- Use a managed warehouse adapter with staging-table merge for atomic bulk upserts.
- Evaluate thresholds by tenant and season, monitor alert precision, and require investigator
  feedback before adding adaptive statistical or machine-learning models.

## Further improvements

Recommended next increments are schema-versioned event contracts, a PostgreSQL/warehouse adapter,
OpenTelemetry metrics, property-based tests, partition-aware processing, backfill manifests,
policy version persistence, and a case-management integration. Robust peer-group baselines (for
example median absolute deviation) should only be added after sufficient history and governance
are available; they should augment, not obscure, the explainable rules.

## License

MIT. See [LICENSE](LICENSE).
