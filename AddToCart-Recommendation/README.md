# Basket Affinity

Basket Affinity is a deterministic batch pipeline that converts completed transaction baskets into contextual item-to-item recommendations. It is designed for multi-tenant commerce systems where product relationships can differ by location and where recommendation snapshots must be published safely.

The reference implementation uses only the Python standard library at runtime. It accepts a documented CSV contract, computes association metrics, and atomically publishes versioned recommendations to SQLite. Its ports make file ingestion and local storage replaceable with warehouse, stream, or API adapters.

## Requirements Analysis

### Functional requirements

- Read completed basket line items for an explicit half-open time window: `[start, end)`.
- Group line items into baskets without mixing tenants or locations.
- Remove duplicate units of the same item before measuring co-occurrence.
- Exclude ineligible items before counting baskets and pairs.
- Generate directional item-to-item candidates within each tenant and location.
- Calculate co-occurrence count, support, confidence, and lift.
- Apply configurable quality thresholds and retain a configurable top K.
- Resolve ranking ties deterministically.
- Publish a complete recommendation snapshot atomically and retain version history.
- Report input, usable-basket, and output counts for orchestration and monitoring.

### Non-functional requirements

- **Correctness:** timezone-aware boundaries, context isolation, stable ranking, and database constraints.
- **Reproducibility:** pinned Python compatibility, a package manifest, sample data, and a deterministic algorithm.
- **Maintainability:** domain logic has no database or orchestration dependency; adapters implement narrow ports.
- **Reliability:** publication occurs in one transaction and the previous snapshot remains queryable.
- **Security:** no embedded credentials, customer attributes, dynamic SQL identifiers, or network endpoints.
- **Observability:** machine-readable run output and structured runtime logs.
- **Portability:** zero third-party runtime dependencies and a vendor-neutral input contract.
- **Scalability:** replaceable ports permit warehouse-native aggregation or partitioned execution without changing business rules.

### Business rules

1. A basket belongs to exactly one tenant, one location, and one event time.
2. Only baskets with at least two distinct eligible items contribute evidence.
3. Repeated quantities do not increase co-occurrence; the signal is basket presence.
4. Recommendations never cross a tenant or location boundary.
5. Relationships are directional: `confidence(A → B)` can differ from `confidence(B → A)`.
6. A candidate must meet every configured threshold.
7. Candidates rank by co-occurrence, confidence, lift, then related item ID.
8. An item cannot recommend itself and each related item appears at most once per source item.
9. Empty valid runs publish an empty snapshot rather than leaving stale recommendations active.

## Architecture

The project follows hexagonal architecture. The domain owns business meaning; the application service coordinates the use case; ports describe external capabilities; adapters handle file and database details. The CLI is the composition root.

```mermaid
flowchart LR
    A["Completed line items"] --> B["BasketSource port"]
    B --> C["BuildRecommendations use case"]
    C --> D["Eligibility policy"]
    C --> E["AffinityEngine"]
    E --> F["Association metrics and deterministic ranking"]
    F --> G["RecommendationStore port"]
    G --> H["Immutable SQLite version"]
    H --> I["Atomic serving pointer"]
```

### Data flow

1. The source adapter validates columns, identifiers, and timezone-aware timestamps.
2. Rows inside the requested interval are grouped into normalized baskets.
3. Eligibility is evaluated before basket, item, and pair counts are accumulated.
4. Each unordered pair is counted once per basket, then emitted in both directions.
5. Support, confidence, and lift are calculated per tenant-location context.
6. Thresholds are applied, candidates are sorted deterministically, and top K is selected.
7. The store inserts a new immutable version and changes the serving pointer in one transaction.

### Design patterns

- **Ports and adapters:** isolates business logic from ingestion, storage, and schedulers.
- **Dependency inversion:** the use case depends on protocols, not concrete infrastructure.
- **Strategy:** item eligibility can be replaced by catalog, policy-service, or reference-table logic.
- **Repository:** snapshot persistence is represented by `RecommendationStore`.
- **Application service:** one explicit workflow owns validation, generation, publication, and reporting.
- **Immutable value objects:** frozen domain records prevent accidental mutation between stages.

## Project Structure

```text
.
├── examples/
│   └── baskets.csv                  # Synthetic input data
├── src/basket_affinity/
│   ├── adapters/
│   │   ├── csv_source.py            # CSV validation and basket assembly
│   │   └── sqlite_store.py          # Transactional, versioned publication
│   ├── cli.py                       # Command-line composition root
│   ├── domain.py                    # Value objects and recommendation policy
│   ├── ports.py                     # Source, store, and eligibility boundaries
│   └── service.py                   # Affinity engine and workflow
├── tests/                           # Unit and adapter integration tests
├── LICENSE
├── pyproject.toml
└── README.md
```

## Module Guide

| Module | Responsibility |
|---|---|
| `domain.py` | Validated baskets, recommendations, thresholds, and UTC time factory |
| `ports.py` | Stable interfaces for ingestion, publication, and item eligibility |
| `service.py` | Pair counting, metric calculation, ranking, and use-case orchestration |
| `adapters/csv_source.py` | Public line-item data contract, validation, time filtering, grouping |
| `adapters/sqlite_store.py` | Schema creation, immutable versions, indexes, serving view, atomic switch |
| `cli.py` | Runtime arguments, dependency wiring, logs, and JSON run report |

## Input Contract

The CSV contains one row per basket item. All identifiers are opaque strings. Timestamps must be ISO 8601 values with a UTC offset.

| Column | Required | Meaning |
|---|---:|---|
| `basket_id` | yes | Unique basket identifier within its tenant/location |
| `tenant_id` | yes | Isolation boundary for an organization or brand |
| `location_id` | yes | Store, branch, channel, or other recommendation context |
| `occurred_at` | yes | Timezone-aware basket completion time |
| `item_id` | yes | Stable catalog item identifier |

The example is synthetic and contains no operational or customer data.

## Recommendation Metrics

For a context with `N` usable baskets:

```text
support(A, B)    = baskets containing A and B / N
confidence(A→B) = baskets containing A and B / baskets containing A
lift(A→B)       = confidence(A→B) / (baskets containing B / N)
```

Co-occurrence captures evidence volume, confidence captures directional relevance, and lift discounts items that are popular regardless of the source item. The default minimum co-occurrence is two; production thresholds should be calibrated using offline evaluation and controlled experiments.

## Quick Start

Python 3.11 or newer is required.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'

basket-affinity \
  --input examples/baskets.csv \
  --database recommendations.db \
  --start 2026-01-01T00:00:00Z \
  --end 2026-02-01T00:00:00Z \
  --min-cooccurrence 2
```

The command prints a JSON report suitable for a scheduler:

```json
{"baskets_read": 5, "baskets_used": 5, "recommendations_published": 6, "version": "..."}
```

Query the active snapshot:

```sql
SELECT tenant_id, location_id, item_id, related_item_id, rank,
       cooccurrence_count, support, confidence, lift
FROM current_recommendations
ORDER BY tenant_id, location_id, item_id, rank;
```

## Development

```bash
pytest
ruff check .
```

The test suite covers normalization, invalid timestamps and policies, context isolation, symmetry, deterministic ties, exclusions, quantity deduplication, half-open windows, workflow reporting, and atomic snapshot changes.

## Deployment Guidance

- Run the CLI from any scheduler and pass scheduler-owned interval boundaries; do not calculate relative dates inside extraction SQL.
- Store credentials in the scheduler or secret manager when implementing external adapters.
- Use read-only source identities and a separate narrowly scoped publishing identity.
- Stage and validate source exports before invoking the pipeline.
- Alert on failures, empty or unexpectedly large inputs, recommendation-count drift, and stale serving versions.
- Define retention for old versions; the reference store intentionally does not delete history automatically.
- Treat item and basket identifiers as commercially sensitive even though customer data is not required.

## Risks and Edge Cases

| Risk or edge case | Current behavior or mitigation |
|---|---|
| Duplicate item quantities | Deduplicated within each basket |
| Single-item baskets | Read and reported, but excluded from evidence |
| Empty valid window | Publishes an empty version to prevent stale results |
| Malformed rows or naive timestamps | Fails fast with the CSV line number |
| Cross-tenant/location leakage | Counts and ranks use composite context keys |
| Ranking ties | Related item ID provides a stable final tie-breaker |
| Very popular items dominate | Lift threshold can filter weak associations |
| Sparse or new items | No recommendation until thresholds are satisfied |
| Deactivated/restricted products | Eligibility strategy removes them before counting |
| Concurrent readers during publication | Readers follow a pointer switched in the same transaction |
| Large baskets | Pair generation is quadratic in distinct basket size |
| Reused basket IDs | Source contract should enforce uniqueness per context; production adapters should quarantine violations |

## Improvement Roadmap

### Production scale

- Add a warehouse adapter that performs partition pruning and pair aggregation close to the data.
- Process context partitions independently and merge only validated manifests.
- Introduce maximum basket-size policies or category-aware sampling for anomalous wholesale baskets.
- Add idempotency keys and advisory locking for concurrent scheduled runs.
- Export OpenTelemetry traces and Prometheus-compatible data-quality metrics.

### Recommendation quality

- Add recency weighting while retaining an auditable unweighted baseline.
- Apply empirical-Bayes smoothing to sparse confidence estimates.
- Blend location evidence with tenant- or category-level priors for cold starts.
- Support inventory, availability, margin, allergen, and merchandising eligibility policies.
- Evaluate recall, coverage, diversity, add-to-cart rate, conversion, and incremental basket value.
- Version policies separately and support champion/challenger experiments.

### Governance

- Add a formal schema registry and rejected-record quarantine.
- Record source interval, policy hash, code version, and quality checks in each run manifest.
- Define deletion, replay, and audit procedures for historical snapshots.
- Add CI for tests, linting, type checking, dependency review, and release artifacts.

## License

Released under the [MIT License](LICENSE).
