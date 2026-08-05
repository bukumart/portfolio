# Data & Analytics Engineering Portfolio

A collection of production-oriented Python projects covering recommendation systems, forecasting, planning, risk analytics, document processing, metric pipelines, and dimensional data warehousing.

The repository contains ten documented portfolio projects. Their current READMEs describe focused reference implementations built around clear business rules, explicit data contracts, deterministic processing, testable architecture, secure configuration, and reliable publication of analytical results.

## Projects

| Project | Summary | Key concepts |
| --- | --- | --- |
| [Basket Affinity](AddToCart-Recommendation/) | Builds contextual item-to-item recommendations from completed transaction baskets using co-occurrence, support, confidence, and lift. | Market-basket analysis, deterministic ranking, multi-tenant isolation, versioned SQLite snapshots |
| [Risk Signal Pipeline](Fraud-Detection/) | Converts normalized transaction events into explainable operational-risk indicators for human investigation. | Rule-based scoring, branch and actor signals, auditability, idempotent batch processing |
| [MIRA Decision Engine](MIRA/) | Supports material allocation decisions and short-horizon market forecasting with explicit constraints, weighted criteria, and uncertainty ranges. | Multi-criteria decision analysis, deterministic ranking, forecasting, explainability |
| [Material Requirements Planner](Material-Requirement-Planning/) | Translates historical finished-item demand into time-phased material replenishment recommendations. | Chronological forecasting, BOM explosion, inventory netting, safety stock, lead times |
| [Menu Recommendation Engine](Menu-Recommendation/) | Produces privacy-aware, query-friendly menu recommendations for locations and pseudonymous customers. | Frequency, quantity and recency scoring, eligibility policy, PostgreSQL publication, run auditing |
| [MetricForge](Metrics-Product/) | Turns canonical multi-tenant events into trustworthy daily business metrics. | Revenue and activity metrics, contract validation, checkpoints, backfills, atomic publication |
| [Receipt Lens](Optical-Character-Recognition/) | Converts receipt images into structured, analytics-ready JSON while retaining confidence and reconciliation metadata. | OCR adapters, image preprocessing, deterministic parsing, decimal-safe amounts, quality warnings |
| [Tenant Analytics Pipeline](Other-Analytics-Pipeline/) | Consolidates tenant-specific operational events into reliable daily analytical aggregates. | Metadata-driven ingestion, bounded incremental windows, deduplication, watermarks, idempotent upserts |
| [BranchCast](Sales-Forecasting/) | Produces explainable daily net-sales forecasts for individual branches and publishes versioned run artifacts. | Time-aware validation, baseline model comparison, deterministic selection, forecast monitoring |
| [Tenant Analytics Warehouse](StarSchema-Dwh/) | Loads tenant-isolated commerce data into a conformed dimensional warehouse with incremental recovery and run auditing. | Star schema, surrogate keys, late-arriving data, daily facts, migrations, Airflow integration |

## Portfolio Highlights

- **Production-minded architecture:** most projects use ports and adapters to keep business logic independent from databases, files, schedulers, and external services.
- **Reliable batch processing:** explicit time windows, deterministic reruns, deduplication, atomic publication, versioned outputs, and durable checkpoints are recurring design principles.
- **Data quality by design:** typed contracts, fail-fast validation, tenant-boundary enforcement, exact decimal arithmetic, and structured rejection reasons protect analytical correctness.
- **Explainable analytics:** recommendation scores, risk reason codes, forecast metrics, ranking contributions, and planning calculations remain inspectable and auditable.
- **Portable reference implementations:** projects include command-line entry points, synthetic examples, automated tests, and replaceable infrastructure adapters.
- **Operational readiness:** the repositories discuss observability, secret management, least-privilege access, orchestration, backfills, late data, and scaling paths.

## Engineering Approach

The portfolio primarily uses Python 3.11+. Most current implementations organize application code as installable packages under `src/`, with tests, synthetic examples, and command-line interfaces. Infrastructure varies by project and includes CSV or JSON contracts, SQLite, PostgreSQL, filesystem artifacts, Docker Compose, and optional Airflow adapters.

Common practices include:

- domain-driven module boundaries and dependency inversion;
- immutable or validated domain models;
- half-open processing windows and UTC-aware timestamps;
- idempotent writes and transactional publication;
- unit and integration testing;
- CLI-based execution suitable for local use or orchestration;
- synthetic sample data with no embedded operational credentials.

## Getting Started

Each project has different dependencies, configuration, and runtime commands. Open the relevant directory and use its README as the authoritative guide.

A typical Python project starts with an isolated environment:

```bash
cd <project-directory>
python3 -m venv .venv
source .venv/bin/activate
```

Then follow the project README for its exact installation command. For example, some packages support a development extra, some have no third-party runtime dependencies, Receipt Lens requires native OCR tooling, and Menu Recommendation includes a PostgreSQL environment through Docker Compose.

## Repository Structure

```text
.
├── AddToCart-Recommendation/          # Basket Affinity
├── Fraud-Detection/                   # Risk Signal Pipeline
├── MIRA/                              # Decision support and forecasting
├── Material-Requirement-Planning/     # Demand-to-material planning
├── Menu-Recommendation/               # Location and customer recommendations
├── Metrics-Product/                   # MetricForge daily metrics
├── Optical-Character-Recognition/     # Receipt Lens
├── Other-Analytics-Pipeline/          # Tenant Analytics Pipeline
├── Sales-Forecasting/                 # BranchCast
├── StarSchema-Dwh/                    # Tenant Analytics Warehouse
├── Format-Folder/                     # Shared folder-layout reference
└── README.md                          # Portfolio overview
```

### Structure inside project folders

The ten documented project folders generally use the following current layout, with project-specific variations:

```text
<project>/
├── src/             # Current installable Python package
├── tests/           # Unit and integration tests
├── examples/        # Synthetic inputs or runnable examples
├── config/          # Runtime configuration, where required
├── migrations/      # Database DDL, where required
├── orchestration/   # Optional scheduler adapters
├── .github/         # CI workflows, where provided
├── pyproject.toml   # Package and tool configuration
├── LICENSE
└── README.md        # Project-specific documentation
```


## Responsible Use

These projects are reference implementations and decision-support tools. Risk indicators, forecasts, recommendations, OCR output, and planning results should be validated against governed data and reviewed by appropriate domain experts before they influence operational decisions.

## Author

**Budi Kukuh**  
Data Analytics Engineer

- GitHub: [bukumart](https://github.com/bukumart)
- Email: [bkukuh23@gmail.com](mailto:bkukuh23@gmail.com)

## License

Each project includes its own license and usage terms. Refer to the `LICENSE` file within the relevant project directory.
