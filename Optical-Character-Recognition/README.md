# Receipt Lens

Receipt Lens is a privacy-first Python pipeline that converts receipt images into structured,
analytics-ready JSON. It combines replaceable image/OCR adapters with deterministic parsing,
exact decimal arithmetic, confidence metadata, and receipt-level reconciliation checks.

The project is designed for local and batch workflows. Its command-line interface is headless,
and its domain layer can be embedded in APIs or workers without importing OpenCV or Tesseract.

## Capabilities

- Validates supported image paths and size before native image decoding.
- Normalizes resolution and uneven illumination for OCR.
- Preserves OCR confidence at document and line-item level.
- Recognizes common dot/comma decimal and thousands separator conventions.
- Extracts merchant, currency hints, line items, subtotal, tax, discount, and total.
- Uses `Decimal` and serializes amounts as strings to avoid floating-point errors.
- Reports machine-readable quality warnings instead of silently accepting weak results.
- Produces UTF-8 JSON on standard output or in a requested file.
- Keeps OCR providers behind interfaces for straightforward replacement and testing.

## Requirements

### Functional requirements

| ID | Requirement |
|---|---|
| FR-01 | Accept a local JPEG, PNG, TIFF, or WebP receipt image. |
| FR-02 | Normalize the image and extract ordered text lines with confidence where available. |
| FR-03 | Parse item descriptions and monetary amounts across common number formats. |
| FR-04 | Classify subtotal, tax, discount, and total separately from purchased items. |
| FR-05 | Infer a currency only when the document contains a recognized marker. |
| FR-06 | Emit a stable, structured JSON document while retaining raw OCR text for review. |
| FR-07 | Surface low confidence, missing items, and arithmetic inconsistency as warnings. |

### Non-functional requirements

- **Maintainability:** domain, use-case, and infrastructure concerns have separate modules.
- **Portability:** the CLI has no desktop/display dependency; OCR dependencies are optional.
- **Correctness:** financial values use exact decimal arithmetic and explicit nulls.
- **Security:** local-only processing by default, bounded input size, extension and decode checks.
- **Testability:** OCR and preprocessing use ports, allowing deterministic in-memory substitutes.
- **Observability:** warnings and confidence are part of the output contract.
- **Scalability:** stateless extraction can run independently in worker processes or containers.

### Business rules

1. A line is an item candidate only when it contains a non-empty description and ends in an amount.
2. Lines containing known summary labels are totals, not items.
3. Currency is nullable; the system never guesses from deployment location.
4. Amounts are preserved as decimal strings in JSON.
5. Expected total is `subtotal + tax - discount`, with a tolerance of `0.02`.
6. OCR confidence below 60 produces a review warning; it does not discard the result.
7. Missing fields remain `null`; extraction does not fabricate values.

## Architecture

Receipt Lens follows ports and adapters (hexagonal architecture). The application owns the
contracts; OpenCV and Tesseract are replaceable infrastructure details.

```mermaid
flowchart LR
    A["CLI / future API"] --> B["Extraction service"]
    B --> C["Image preprocessor port"]
    C --> D["OpenCV adapter"]
    B --> E["OCR engine port"]
    E --> F["Tesseract adapter"]
    B --> G["Deterministic receipt parser"]
    G --> H["Immutable domain model"]
    B --> I["Quality and reconciliation rules"]
    H --> J["JSON output"]
    I --> J
```

### Data flow

1. The CLI validates configuration and delegates one image to the extraction use case.
2. The service resolves and validates the file before decoding.
3. The image adapter downsizes oversized images, converts to grayscale, normalizes illumination,
   and applies automatic thresholding.
4. The OCR adapter groups recognized tokens into ordered lines and calculates confidence.
5. The parser classifies price-bearing lines using generalized labels and locale-aware amounts.
6. The service checks confidence and reconciles declared totals.
7. The immutable receipt is converted to precision-safe JSON.

## Project structure

```text
.
├── src/receipt_lens/
│   ├── domain.py       # Immutable OCR and receipt entities plus JSON-safe serialization
│   ├── ports.py        # Image preprocessing and OCR provider contracts
│   ├── parser.py       # Monetary normalization and deterministic field classification
│   ├── application.py  # Extraction use case, input policy, and data-quality rules
│   ├── adapters.py     # Headless OpenCV and Tesseract implementations
│   └── cli.py          # Argument parsing, error boundary, and JSON delivery
├── tests/              # Unit and use-case tests with fake adapters
├── examples/           # Documented output contract
├── pyproject.toml      # Packaging, dependencies, and quality-tool configuration
└── LICENSE
```

## Installation

Python 3.10 or newer and the Tesseract executable are required for real image extraction.

```bash
# Ubuntu / Debian
sudo apt-get install tesseract-ocr

# macOS
brew install tesseract
```

Install the package and its OCR adapters:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[ocr]'
```

For development tools:

```bash
python -m pip install -e '.[ocr,dev]'
```

## Usage

Write structured output to the terminal:

```bash
receipt-lens ./receipt.png
```

Select installed OCR language data, force a decimal convention, and write a file:

```bash
receipt-lens ./receipt.png --language eng --decimal-separator . --output result.json
```

The command returns exit code `0` on extraction success and `2` for expected input, dependency,
or decoding errors. A successful extraction may still contain warnings requiring human review.
See [`examples/receipt.json`](examples/receipt.json) for the output contract.

## Development

```bash
PYTHONPATH=src python -m unittest discover -s tests
ruff check .
mypy
```

Tests deliberately substitute preprocessing and OCR at their interfaces. This keeps business-rule
tests fast and deterministic; a production deployment should add a separate, versioned integration
fixture suite for the installed OCR engine.

## Risks and edge cases

- Folded, curved, cropped, blurred, handwritten, or multi-column receipts may require layout-aware
  models rather than classical preprocessing.
- Summary labels vary by merchant and language; unknown labels can be classified as items.
- OCR can confuse punctuation and digits, particularly `0/O`, `1/I`, and decimal separators.
- A trailing number can be a SKU, date fragment, or loyalty value rather than a price.
- Currency markers can be absent or ambiguous, and a receipt may show converted amounts.
- Arithmetic agreement is evidence of consistency, not proof that every item was extracted.
- Native image decoders and OCR engines should be isolated with CPU, memory, and execution limits
  when processing untrusted uploads.
- Raw receipt text may contain personal or payment-related data. Apply encryption, retention,
  redaction, access controls, and audit policies before persistence.

## Design improvements over a typical OCR script

- Imports have no side effects; all execution begins at an explicit application boundary.
- GUI previews are removed, enabling containers, CI, and remote workers.
- Provider protocols prevent OCR tooling from leaking into parsing and business rules.
- Output is a versionable data contract rather than console-only text.
- Confidence and reconciliation make uncertain results visible to downstream consumers.
- Locale-aware `Decimal` parsing replaces a single-format regular-expression filter.
- Optional infrastructure dependencies keep the core lightweight and independently testable.

## Roadmap

- Add schema versioning and JSON Schema validation.
- Support quantities, unit prices, dates, payment types, and merchant normalization.
- Add language-specific label packs rather than expanding one global keyword list.
- Introduce document-orientation and layout adapters with benchmarked fixture datasets.
- Provide an asynchronous API with idempotency keys, object storage, and a human-review queue.
- Publish extraction accuracy, reconciliation rate, latency, and drift metrics.
- Add redaction policies and configurable raw-text retention.

## Contributing

Contributions are welcome. Add tests for new parsing behavior, avoid real receipts containing
personal data, and document any new output fields as compatibility-sensitive changes.

## License

Released under the [MIT License](LICENSE).
