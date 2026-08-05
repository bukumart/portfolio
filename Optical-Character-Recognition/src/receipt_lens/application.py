"""Use case orchestration and receipt-level data quality checks."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Generic, TypeVar

from receipt_lens.domain import Receipt
from receipt_lens.parser import ReceiptParser
from receipt_lens.ports import ImagePreprocessor, OcrEngine

ImageT = TypeVar("ImageT")


class InputValidationError(ValueError):
    """Raised before an unsafe or unsupported input reaches native libraries."""


class ReceiptExtractionService(Generic[ImageT]):
    def __init__(
        self,
        preprocessor: ImagePreprocessor[ImageT],
        ocr: OcrEngine[ImageT],
        parser: ReceiptParser | None = None,
        *,
        max_file_bytes: int = 20 * 1024 * 1024,
    ) -> None:
        self.preprocessor = preprocessor
        self.ocr = ocr
        self.parser = parser or ReceiptParser()
        self.max_file_bytes = max_file_bytes

    def extract(self, source: Path, *, language: str = "eng") -> Receipt:
        source = source.expanduser().resolve()
        self._validate(source)
        image = self.preprocessor.prepare(source)
        document = self.ocr.recognize(image, language=language)
        merchant, currency, items, totals = self.parser.parse(document)
        warnings: list[str] = []
        if not items:
            warnings.append("no_line_items_detected")
        if document.mean_confidence is not None and document.mean_confidence < 60:
            warnings.append("low_ocr_confidence")
        if totals.subtotal is not None and totals.total is not None:
            expected = (
                totals.subtotal
                + (totals.tax or Decimal(0))
                - (totals.discount or Decimal(0))
            )
            if abs(expected - totals.total) > Decimal("0.02"):
                warnings.append("totals_do_not_reconcile")

        return Receipt(
            source=str(source),
            merchant=merchant,
            currency=currency,
            items=items,
            totals=totals,
            raw_text="\n".join(line.text for line in document.lines),
            ocr_confidence=document.mean_confidence,
            warnings=tuple(warnings),
        )

    def _validate(self, source: Path) -> None:
        if not source.is_file():
            raise InputValidationError(f"Input file does not exist: {source}")
        if source.suffix.lower() not in {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}:
            raise InputValidationError(f"Unsupported image extension: {source.suffix or '<none>'}")
        if source.stat().st_size > self.max_file_bytes:
            raise InputValidationError(f"Input exceeds {self.max_file_bytes} bytes")
