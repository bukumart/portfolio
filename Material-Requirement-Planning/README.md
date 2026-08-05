# Material Requirements Planner

A transparent, dependency-light planning engine that turns historical finished-item demand into time-phased material replenishment recommendations. It combines chronological demand forecasting, bill-of-materials (BOM) explosion, inventory netting, safety stock, lead times, minimum order quantities, and order multiples in one testable Python package.

The project is designed as a portable planning core. CSV adapters make it immediately runnable, while the domain and application layers can be embedded behind warehouse, API, event-stream, or orchestration adapters without changing business rules.

## Why this project exists

Demand planning and material planning are related but distinct concerns. A useful system must first estimate how many finished items will be required and then translate that demand into materials while accounting for operational constraints. Treating those concerns as a single database script makes validation, reuse, and change control difficult.

This implementation establishes explicit contracts between forecasting and planning:

```text
Historical demand
      │
      ▼
Chronological forecast ──► Finished-item demand by date and location
                                      │
                                      ▼
                              BOM explosion
                                      │
                                      ▼
                              Gross material needs
                                      │
                                      ▼
Inventory + receipts + policy ──► Planned replenishment and release dates
```

## Requirements analysis

### Functional requirements

- Ingest non-negative daily demand at organization, location, and finished-item grain.
- Generate a configurable daily forecast horizon for every observed demand series.
- Compare forecasting baselines using chronological holdout data and retain the selected method and validation MAE.
- Fall back safely when history is sparse and prevent negative forecasts.
- Explode finished-item forecasts through an organization-scoped BOM.
- Adjust component demand for expected waste and process yield.
- Aggregate shared materials across finished items at material, location, and date grain.
- Net gross requirements against on-hand inventory and scheduled receipts in date order.
- preserve safety stock and apply lead time, minimum order quantity, and order-multiple constraints.
- Export both the demand forecast and time-phased material plan.

### Non-functional requirements

- **Deterministic:** identical inputs and configuration produce identical outputs.
- **Auditable:** forecasts contain the selected method and validation error; replenishment exposes gross demand, planned quantity, release date, and projected inventory.
- **Tenant-safe:** organization is part of every identity and BOM lookup.
- **Portable:** the planning core uses only the Python standard library.
- **Testable:** I/O is outside the domain and application rules.
- **Extensible:** forecast models, repositories, and result sinks can be replaced independently.
- **Secure by default:** no credentials, proprietary connections, dynamic dependency installation, or embedded warehouse queries.
- **Numerically safe:** material calculations use `Decimal`; quantities are validated at boundaries.

### Business rules

1. Demand and inventory quantities cannot be negative.
2. Future-dated actual sales are excluded from model training.
3. Missing calendar dates are treated as zero demand by default; this is configurable because a missing record may instead mean a closed location or incomplete ingestion.
4. Sparse series use a recent-mean fallback and are explicitly marked as such.
5. A BOM component is unique per organization, finished item, and material.
6. Gross material demand is calculated as:

   ```text
   finished demand × component quantity × (1 + waste factor) ÷ yield factor
   ```

7. Requirements are netted chronologically so the same on-hand quantity cannot satisfy multiple dates.
8. Safety stock is protected on every planning date.
9. Positive shortages are raised to the minimum order quantity and then rounded up to the order multiple.
10. Planned release date equals requirement date minus supplier lead time.
11. A finished item without a BOM creates no material requirement; production deployments should monitor this as a data-quality exception.

## Architecture

The code follows a lightweight hexagonal architecture. Business concepts do not import CSV, CLI, database, or orchestration concerns.

```text
src/mrp_planner/
├── domain/
│   ├── models.py          # Validated immutable business entities
│   └── policies.py        # Replenishment rounding policy
├── application/
│   ├── forecasting.py     # Forecast selection and generation use case
│   ├── planning.py        # BOM explosion and inventory netting use case
│   └── pipeline.py        # End-to-end application facade
├── infrastructure/
│   └── csv_io.py          # CSV input and output adapters
├── config.py              # Validated runtime configuration
└── cli.py                 # Command-line entry point
tests/                     # Unit and end-to-end adapter tests
examples/                  # Small synthetic input dataset
.github/workflows/ci.yml   # Lint, test, and coverage workflow
```

### Module responsibilities

| Module | Responsibility |
|---|---|
| `domain.models` | Defines immutable sales, forecast, BOM, inventory-policy, and requirement records with boundary validation. |
| `domain.policies` | Implements MOQ and pack-size rounding independently of storage and forecasting. |
| `application.forecasting` | Builds bounded daily series, performs chronological validation, selects a transparent baseline, and creates non-negative forecasts. |
| `application.planning` | Validates BOM uniqueness, explodes demand, aggregates materials, consumes available inventory, and calculates planned orders. |
| `application.pipeline` | Coordinates ports and use cases without embedding business logic. |
| `infrastructure.csv_io` | Converts stable CSV contracts into domain records and writes result datasets. |
| `cli` | Validates operator arguments and invokes the pipeline. |

The Strategy pattern is used for forecast candidates, an Application Service coordinates each use case, immutable Value Objects protect core invariants, and adapters isolate external formats. A future warehouse adapter can therefore implement the same input/output contract without coupling SQL to planning logic.

## Data flow

1. `sales.csv` is parsed into validated daily demand records.
2. Records after the `as_of` date are ignored and duplicates at the same grain are aggregated.
3. Each series is calendarized over the configured lookback window.
4. Recent-mean and weekday-mean strategies are evaluated on a chronological holdout window.
5. The lowest-MAE eligible strategy generates the requested horizon; sparse history uses the documented fallback.
6. Forecasts are matched to organization-scoped BOM components.
7. Component quantities are adjusted for yield and waste and aggregated by date.
8. Available inventory is consumed sequentially; shortages trigger constrained planned orders.
9. Forecast and material-requirement datasets are written independently.

## Input contracts

All dates use ISO 8601 (`YYYY-MM-DD`), identifiers are non-empty strings, and numeric quantities use base units.

### `sales.csv`

| Column | Required | Description |
|---|---:|---|
| `organization_id` | yes | Tenant or legal-entity identifier. |
| `location_id` | yes | Demand and stocking location. |
| `item_id` | yes | Finished-item identifier. |
| `business_date` | yes | Date of actual demand. |
| `quantity` | yes | Non-negative observed quantity. |

### `bom.csv`

| Column | Required | Default | Description |
|---|---:|---:|---|
| `organization_id` | yes | — | BOM owner. |
| `finished_item_id` | yes | — | Forecasted item. |
| `material_id` | yes | — | Consumed material. |
| `quantity_per_unit` | yes | — | Material base units per finished unit. |
| `yield_factor` | no | `1` | Expected yield in `(0, 1]`. |
| `waste_factor` | no | `0` | Additional non-negative expected waste ratio. |

### `inventory.csv`

| Column | Required | Default | Description |
|---|---:|---:|---|
| `organization_id`, `location_id`, `material_id` | yes | — | Unique inventory-policy identity. |
| `on_hand` | no | `0` | Usable stock at the planning boundary. |
| `scheduled_receipts` | no | `0` | Confirmed inbound supply available to the horizon. |
| `safety_stock` | no | `0` | Inventory floor to protect. |
| `lead_time_days` | no | `0` | Calendar days between release and requirement. |
| `minimum_order_quantity` | no | `0` | Minimum positive replenishment. |
| `order_multiple` | no | `1` | Pack or lot-size increment. |

## Output contracts

`forecasts.csv` contains organization, location, item, demand date, forecast quantity, selected method, and holdout MAE. `material_requirements.csv` contains organization, location, material, requirement date, release date, gross quantity, planned order quantity, and projected on-hand inventory.

These outputs are planning recommendations, not executable purchase orders. Approval, supplier calendars, budgets, and procurement controls belong in downstream workflows.

## Installation

Python 3.11 or newer is required.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

For development:

```bash
python -m pip install -e '.[dev]'
ruff check .
pytest --cov=mrp_planner
```

## Usage

Run the included synthetic example:

```bash
mrp-planner \
  --input examples \
  --output output \
  --as-of 2026-07-31 \
  --horizon-days 28
```

The command writes `output/forecasts.csv` and `output/material_requirements.csv`. The same workflow can be invoked as a library:

```python
from datetime import date

from mrp_planner import PlanningConfig, PlanningPipeline

pipeline = PlanningPipeline(PlanningConfig(horizon_days=42))
pipeline.run_csv("examples", "output", as_of=date(2026, 7, 31))
```

## Risks and edge cases

- **Missing data versus zero sales:** calendarization defaults to zero, which is wrong for ingestion outages or store closures. Set `missing_sales_as_zero=False` or pre-classify operational calendars.
- **New items and locations:** a recent mean is intentionally conservative but cannot infer analogous-item demand. Supply an upstream launch forecast for cold starts.
- **Promotions and events:** simple baselines do not know future price, promotion, weather, payday, or local-event effects.
- **BOM validity:** this version assumes one effective BOM across the horizon. Versioned effective dates and substitutions are needed for changing recipes.
- **Units of measure:** all quantities must already be in compatible base units. Conversion and dimensional checks should occur at ingestion.
- **Scheduled receipts:** the portable CSV contract treats receipts as available at the planning boundary. A production adapter should time-phase receipts by expected date.
- **Lead-time calendars:** lead time uses calendar days and does not account for weekends, holidays, cutoff times, or supplier calendars.
- **Returns and corrections:** negative source transactions must be resolved into non-negative daily demand before ingestion.
- **Forecast uncertainty:** point forecasts understate risk. Service-level safety stock should eventually use forecast-error distributions and lead-time variability.
- **Scalability:** in-memory processing is suitable for bounded datasets. Large deployments should partition by organization/location and stream results through a warehouse or distributed adapter.

## Improvement roadmap

### Planning quality

- Add intermittent-demand methods such as Croston variants and richer seasonal baselines.
- Support externally supplied forecasts, promotions, closures, and item supersession.
- Add prediction intervals and service-level-driven safety stock.
- Introduce effective-dated, multi-level BOMs with cycle detection and approved substitutions.
- Time-phase purchase orders, transfers, work orders, reservations, and backorders.
- Add supplier calendars, shelf life, capacity, budget, and storage constraints.

### Platform and operations

- Define repository ports for PostgreSQL, object storage, and analytical warehouses.
- Publish OpenTelemetry metrics for coverage, fallback rate, accuracy, stockout exposure, and planning latency.
- Add idempotent run IDs, input snapshots, lineage metadata, and reconciliation totals.
- Partition high-volume runs and introduce orchestration adapters for Airflow, Dagster, or managed schedulers.
- Add schema contracts and data-quality gates for missing BOMs, unit incompatibility, stale inventory, duplicates, and late-arriving facts.
- Add scenario comparison, planner overrides, approval workflow, and an explainability API.

## License

Released under the [MIT License](LICENSE).
