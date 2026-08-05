# BranchCast

BranchCast is a multi-tenant pipeline for producing explainable daily net-sales forecasts at branch level. It provides strict input validation, time-aware model evaluation, deterministic model selection, and atomic publication of versioned forecast artifacts.

The core pipeline uses only the Python standard library and is independent of any database, scheduler, or cloud platform. Infrastructure-specific sources and publishers can be added through well-defined ports without changing the forecasting domain.

## Requirements

### Functional requirements

- Accept daily sales aggregates identified by tenant, branch, and date.
- Calculate net sales as `gross_sales - discounts - refunds - non_sales`.
- Process each time series independently so an ineligible branch does not prevent other branches from completing.
- Validate history length, observation density, duplicate business keys, and recent branch activity.
- Fill missing dates within a series with zero under the assumption that no sales occurred. Upstream systems must provide explicit rows when missing data has a different meaning.
- Evaluate multiple forecasting strategies using a chronological holdout window.
- Select the model with the lowest MAE, using sMAPE and model name as deterministic tie-breakers.
- Produce forecasts, candidate-model metrics, rejected-series details, and a run manifest.
- Support historical replay through an explicit `--as-of` cutoff date.
- Publish each run to an immutable directory and update `latest.json` atomically.

### Non-functional requirements

- **Reproducible:** no runtime dependency installation and no third-party packages required by the core pipeline.
- **Maintainable:** type hints, immutable domain models, clear module boundaries, and automated tests.
- **Portable:** runs on Python 3.11+ across Linux and macOS and remains orchestration-agnostic.
- **Reliable:** fail-fast contract validation, all-or-nothing publication, unique run identifiers, and deterministic results.
- **Observable:** structured run summaries, model metrics, rejection reasons, UTC timestamps, and artifact record counts.
- **Secure:** no embedded credentials; infrastructure adapters can use externally managed secrets.
- **Extensible:** stateless application services and explicit ports support future parallel processing and alternative storage systems.

### Business rules

1. Each input row must be unique by `(tenant_id, branch_id, sales_date)`.
2. `discounts`, `refunds`, and `non_sales` must be non-negative. `gross_sales` may be negative to support accounting corrections.
3. Observations after the configured cutoff date are excluded from training.
4. A series must satisfy both the minimum calendar-history and minimum observed-days thresholds.
5. A branch is considered inactive when the number of days since its latest non-zero net sale reaches the configured activity window.
6. Missing calendar dates between the first observation and the cutoff date are imputed as zero.
7. Negative forecasts are floored to zero by default. The policy can be changed to `allow`.
8. Validation uses the latest chronological block rather than a random split to prevent future-data leakage.

## Architecture

```mermaid
flowchart LR
    Source["CSV or custom source adapter"] --> Contract["Contract validation"]
    Contract --> Service["Forecasting application service"]
    Service --> Rules["Eligibility and daily continuity"]
    Rules --> Models["Forecasting strategies"]
    Models --> Evaluation["Chronological evaluation"]
    Evaluation --> Publisher["Atomic publisher adapter"]
    Publisher --> Run["Immutable run artifacts"]
    Publisher --> Latest["latest.json pointer"]
```

BranchCast follows a Ports and Adapters architecture and uses the Strategy pattern for forecasting models. `SalesSource` and `ForecastPublisher` define infrastructure boundaries, while CSV and filesystem implementations are provided as default adapters. Each model implements the same `fit` and `predict` behavior, allowing additional forecasting strategies to be introduced without changing the application service.

## Project structure

```text
.
├── .github/workflows/ci.yml       # Build, test, and smoke-test workflow
├── config/example.json            # Example local configuration
├── data/                          # Incoming and published artifacts
├── examples/daily_sales.csv       # Synthetic example dataset
├── src/branchcast/
│   ├── adapters.py                # CSV source and atomic filesystem publisher
│   ├── cli.py                     # Command-line composition root
│   ├── config.py                  # Validated runtime settings
│   ├── domain.py                  # Entities, value objects, and domain errors
│   ├── models.py                  # Forecasting strategies
│   ├── ports.py                   # Source and publisher protocols
│   └── service.py                 # Eligibility, evaluation, and pipeline use cases
├── tests/                         # Unit and integration tests
├── LICENSE
└── pyproject.toml
```

### Module responsibilities

| Module | Responsibility |
| --- | --- |
| `domain` | Immutable domain types, net-sales calculation, policies, and contract errors |
| `config` | JSON and environment configuration with invariant validation |
| `ports` | Source and publisher protocols that isolate the core from infrastructure |
| `adapters` | CSV parsing and validation, plus atomic versioned publication |
| `models` | Seasonal naive, weekday mean, and linear trend with weekday residuals |
| `service` | Series grouping, eligibility checks, chronological validation, model selection, and inference |
| `cli` | Dependency wiring, logging, cutoff arguments, and run summaries |

## Data flow

1. The source adapter reads and validates the complete input contract.
2. Observations are grouped by tenant and branch, and records after the cutoff date are excluded.
3. Eligibility rules reject series with insufficient history, sparse observations, or no recent activity.
4. Missing calendar dates are converted to zero-valued observations, and the latest block is reserved for validation.
5. Every forecasting strategy is trained on the pre-validation history and evaluated using MAE and sMAPE.
6. The winning strategy is retrained using all available history through the cutoff date.
7. Generated values are processed according to the configured negative-forecast policy.
8. Forecasts, metrics, rejections, and a manifest are written to a staging directory. The directory is then moved into place and `latest.json` is updated last.

## Data contract

Input must be a UTF-8 CSV file with the following columns:

| Column | Required | Description |
| --- | --- | --- |
| `tenant_id` | Yes | Non-empty tenant identifier |
| `branch_id` | Yes | Non-empty branch identifier |
| `sales_date` | Yes | ISO date in `YYYY-MM-DD` format |
| `gross_sales` | Yes | Finite numeric gross-sales value |
| `discounts` | No | Non-negative numeric value; defaults to 0 |
| `refunds` | No | Non-negative numeric value; defaults to 0 |
| `non_sales` | No | Non-negative numeric value; defaults to 0 |

The input represents a generic daily business aggregate. Mapping data from a POS, ERP, data warehouse, or event stream is the responsibility of the corresponding source adapter or upstream transformation.

## Installation and usage

BranchCast has no external runtime dependencies.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --no-deps -e .
branchcast --config config/example.json --as-of 2026-06-28
```

It can also run directly from the source tree:

```bash
PYTHONPATH=src python -m branchcast \
  --config config/example.json \
  --as-of 2026-06-28
```

Each successful execution creates `data/published/run-<UTC run ID>/` containing:

- `forecasts.csv`: forecasts by tenant, branch, and date, including the selected model.
- `metrics.csv`: MAE, sMAPE, validation-point count, and selection status for every candidate model.
- `rejections.csv`: series excluded from forecasting and their structured rejection reasons.
- `manifest.json`: run status and artifact record counts.
- `latest.json`: an atomic pointer to the latest successful run.

For production deployments, configuration can be supplied through environment variables and the same command can be scheduled with Airflow, Dagster, Prefect, Kubernetes CronJobs, or another orchestration platform:

```bash
export BRANCHCAST_INPUT_PATH=/data/incoming/daily_sales.csv
export BRANCHCAST_OUTPUT_DIRECTORY=/data/published
export BRANCHCAST_HORIZON_DAYS=30
branchcast
```

Additional supported variables include:

| Variable | Default | Description |
| --- | --- | --- |
| `BRANCHCAST_MIN_HISTORY_DAYS` | `90` | Minimum calendar history required |
| `BRANCHCAST_MIN_OBSERVED_DAYS` | `45` | Minimum number of explicit input observations |
| `BRANCHCAST_ACTIVITY_WINDOW_DAYS` | `30` | Maximum period without non-zero net sales |
| `BRANCHCAST_VALIDATION_DAYS` | `14` | Chronological validation-window length |
| `BRANCHCAST_SEASON_DAYS` | `7` | Seasonal-naive period |
| `BRANCHCAST_NEGATIVE_POLICY` | `floor_zero` | Either `floor_zero` or `allow` |

## Testing

Run the complete test suite with:

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

The suite covers input-contract validation, duplicate keys, non-finite amounts, all forecasting strategies, model selection, missing calendar dates, inactive branches, non-negative forecast behavior, and end-to-end atomic publication.

GitHub Actions runs the same tests and a CLI smoke test for every push and pull request.

## Risks and edge cases

- A missing date may represent a closed branch or an ingestion failure. Zero imputation should be replaced with quarantine or an explicit availability signal when upstream systems cannot guarantee the intended semantics.
- Branch openings, closures, renovations, promotions, price changes, stockouts, and other regime changes are not represented by calendar-only models.
- MAE is straightforward to interpret but may favor conservative models. sMAPE is used only as a secondary metric because it can become unstable around zero.
- Seasonal baselines do not model long-term growth, while linear trends may over-project it. Forecast drift must be monitored before forecasts drive operational decisions.
- The default CSV adapter loads a complete file into memory. Large deployments should use partition-aware or streaming adapters.
- Filesystem publication is suitable for batch interchange. A warehouse publisher should add transactions, merge keys, retention rules, and least-privilege access.
- Time-based run identifiers may collide when concurrent processes use an identical clock value. Production orchestrators should provide a unique logical run identifier.

## Design improvements

- Chronological validation prevents leakage introduced by random train/test splits.
- Simple baselines always participate in model selection, so additional complexity must demonstrate measurable value.
- Training and inference use the same fitted model objects, avoiding feature-column mismatches.
- Eligibility is expressed as configuration-driven policy rather than branch-specific exceptions.
- Ineligible series are represented as explicit rejection artifacts instead of being silently skipped.
- Versioned artifacts and atomic pointer updates prevent consumers from reading partially published results.
- The core domain does not depend on database clients, schedulers, notebook state, or private utility packages.

## Production roadmap

1. Add warehouse source and publisher adapters with incremental watermarks, transactions, and contract tests.
2. Introduce holiday calendars, promotions, pricing, payday effects, lags, rolling statistics, and known-future covariates.
3. Implement multi-fold rolling-origin backtesting, prediction intervals, WAPE, bias monitoring, and a champion-challenger model registry.
4. Add data-quality and drift monitoring, OpenTelemetry instrumentation, lineage, alerting, and per-tenant service objectives.
5. Add partitioned execution and controlled concurrency while preserving failure isolation between tenants.
6. Introduce hierarchical forecasting so cold-start branches can borrow patterns from regional or brand-level series.
7. Version input and output schemas and define a backward-compatible migration policy.
8. Add human review and cost-sensitive evaluation before forecasts drive inventory, staffing, or purchasing decisions.

## License

BranchCast is available under the [MIT License](LICENSE). The included example dataset is entirely synthetic.
