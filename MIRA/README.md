# MIRA Decision Engine

MIRA is an auditable decision-support engine for material allocation and short-horizon
market forecasting. It helps planning teams screen operational candidates against explicit
quality constraints, compare feasible alternatives using configurable business priorities,
and produce deterministic market baselines with uncertainty ranges.

The engine is industry-neutral at its core. Attribute names, material types, constraints, and
decision criteria are supplied by the caller instead of being embedded in the codebase.

> MIRA supports expert decisions; it does not automate engineering, commercial, safety, or
> investment approval. Results must be reviewed with governed source data and approved policy.

## Requirements analysis

### Functional requirements

- Accept material candidates with identity, location, type, available quantity, numeric
  attributes, and unit cost.
- Define scenarios with a required material type, inclusive minimum/maximum constraints, and
  weighted maximize/minimize criteria.
- Exclude infeasible candidates before scoring and return a clear domain error when none remain.
- Normalize criteria measured in different units, calculate a weighted utility score, provide
  per-criterion contributions, and rank deterministically.
- Accept dated positive observations and forecast an inclusive future date range.
- Return point estimates, uncertainty bounds, model metadata, and JSON-serializable CLI output.

### Non-functional requirements

- **Auditability:** scenario inputs and score contributions explain every ranking.
- **Determinism:** identical input produces identical output; ties use a stable identifier.
- **Reliability:** invalid ranges, missing criteria, duplicates, non-finite values, and insufficient
  history fail explicitly.
- **Maintainability:** domain logic is independent from transport and storage concerns.
- **Portability:** the runtime uses only the Python standard library and supports Python 3.11+.
- **Testability:** use cases expose synchronous, side-effect-free methods with unit coverage.
- **Security:** no dynamic code execution, hidden network access, or credentials are required.
- **Scalability:** application services are stateless and can be placed behind batch, queue, or API
  adapters. Very large candidate sets should use a vectorized or database-backed scoring adapter.

### Business rules

1. Candidate and scenario material types must match exactly.
2. Zero-quantity candidates are not actionable and are excluded.
3. Constraint boundaries are inclusive; a missing constrained attribute makes a candidate
   infeasible.
4. Every scored criterion must exist on every feasible candidate. `quantity` and `unit_cost` are
   built-in criteria; other names resolve from the candidate's attributes.
5. Criterion weights must be finite and positive and are normalized to sum to one.
6. Benefit criteria maximize utility; cost criteria minimize it.
7. A criterion with the same value for all candidates is neutral and gives every candidate its
   full weighted contribution. This avoids penalizing candidates for a non-discriminating factor.
8. Forecasts start strictly after the last observation, require at least three unique dates, and
   never emit a negative value or lower bound.

## Architecture

MIRA follows hexagonal architecture with a functional core. Domain models enforce invariants;
application services implement use cases; adapters translate external contracts. This prevents
CLI, API, database, or model-serving concerns from leaking into decision policy.

```mermaid
flowchart LR
    J["JSON request"] --> CLI["CLI adapter"]
    API["Future HTTP or event adapter"] -.-> APP
    CLI --> APP["Application services"]
    APP --> R["Ranking service"]
    APP --> F["Forecast service"]
    R --> D["Immutable domain models"]
    F --> D
    R --> O1["Rank + score contributions"]
    F --> O2["Forecast + uncertainty"]
```

### Data flow

**Ranking:** input adapter → domain validation → material-type and constraint screening → metric
range calculation → direction-aware min-max utility → normalized weight contributions → stable
sort → serialized result.

**Forecasting:** input adapter → date/value validation → chronological ordering → exponentially
smoothed level → recent trend estimate → empirical residual uncertainty → non-negative daily
forecast points → serialized result.

The forecast intentionally acts as a transparent baseline. A trained statistical or machine
learning model should only replace it after time-series backtesting, registry/versioning, and
drift monitoring are available.

## Project structure

```text
.
├── src/mira/
│   ├── domain/
│   │   ├── models.py          # Immutable entities, value objects, and invariants
│   │   └── errors.py          # Stable domain error vocabulary
│   ├── application/
│   │   ├── ranking.py         # Feasibility and explainable ranking use case
│   │   └── forecasting.py     # Deterministic level/trend forecasting use case
│   └── adapters/
│       └── cli.py             # JSON file command-line adapter
├── examples/                  # Vendor-neutral example requests
├── tests/                     # Unit and adapter contract tests
├── .github/workflows/ci.yml   # Lint, type-check, and test quality gate
└── pyproject.toml             # Package, tools, and executable configuration
```

## Module responsibilities

- `domain.models` owns valid states. Frozen, slotted dataclasses prevent accidental mutation and
  mutable attribute mappings are copied and exposed read-only.
- `domain.errors` gives callers predictable errors without coupling them to Python internals.
- `application.ranking` owns generic feasibility and multi-criteria decision policy. Score
  contributions make sensitivity analysis and review straightforward.
- `application.forecasting` owns the baseline forecasting policy and empirical intervals. It does
  not train hidden models or use random splits inappropriate for time series.
- `adapters.cli` maps JSON boundary data into typed domain values and maps results back to JSON.

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

Development tools are optional:

```bash
python -m pip install -e '.[dev]'
```

## Usage

Run the included requests:

```bash
mira rank examples/ranking.json
mira forecast examples/forecast.json
```

Use the application API directly:

```python
from mira import RankingService
from mira.domain.models import (
    AllocationScenario,
    DecisionCriterion,
    MaterialCandidate,
    RangeConstraint,
)

candidates = [
    MaterialCandidate(
        candidate_id="ZONE-A",
        location="north",
        material_type="saprolite",
        quantity=120_000,
        attributes={"nickel_grade": 1.82},
        unit_cost=31.5,
    )
]
scenario = AllocationScenario(
    scenario_id="BASE-2026",
    material_type="saprolite",
    constraints=(RangeConstraint("nickel_grade", minimum=1.6),),
    criteria=(DecisionCriterion("nickel_grade", 5, "maximize"),),
)

ranking = RankingService().rank(candidates, scenario)
```

## Verification

```bash
ruff check .
mypy src
pytest --cov=mira --cov-report=term-missing
# Dependency-free test runner:
PYTHONPATH=src python -m unittest discover -s tests
```

CI runs the same checks on pushes and pull requests.

## Risks and edge cases

- **Input units:** the engine cannot infer unit mismatches. Producers must publish a governed data
  contract and normalize currency, mass, grade, and time units before invocation.
- **Correlated criteria:** overlapping criteria can double-count a business preference. Weight
  approval and sensitivity analysis remain mandatory.
- **Outliers:** min-max utility is sensitive to extreme candidates. A future policy may use
  approved percentile caps, but must retain original values for audit.
- **Small candidate sets:** a single feasible candidate scores `1.0`; this indicates feasibility,
  not proof of economic superiority.
- **Missing observations:** forecasts support irregular historical dates, but trend is calendar-day
  based. Business-day or exchange-calendar semantics require a dedicated calendar port.
- **Regime changes:** a smoothed baseline cannot anticipate structural market shocks. Intervals
  describe historical residual variation, not all future risk.
- **Scale:** in-memory scoring is appropriate for bounded planning batches, not unbounded streams.

## Design improvements and roadmap

1. Add JSON Schema or OpenAPI adapters with request IDs and versioned contracts.
2. Introduce repository ports for governed object storage or analytical databases, preserving the
   domain's independence from infrastructure.
3. Add scenario versioning, approval state, actor identity, and immutable audit events.
4. Add sensitivity analysis, Pareto-front reporting, and policy-approved robust normalization.
5. Establish rolling-origin backtests and naive/seasonal benchmarks before adding ARIMA, gradient
   boosting, or external model-serving adapters.
6. Add forecast/model registry metadata, data lineage, drift alerts, and reproducible training jobs.
7. Add observability at adapters: structured logs, traces, latency/error metrics, and redaction.
8. Add authenticated API and asynchronous batch adapters with idempotency and resource limits.

## Contributing

Create a focused branch, add tests for behavior changes, and run all verification commands before
opening a pull request. New domain policies should remain free of transport and persistence logic.

## License

Licensed under the [MIT License](LICENSE).
