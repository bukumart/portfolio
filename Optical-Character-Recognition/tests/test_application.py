from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from receipt_lens.application import ReceiptExtractionService
from receipt_lens.domain import OcrDocument, TextLine


class FakePreprocessor:
    def prepare(self, source: Path) -> str:
        return source.name


class FakeOcr:
    def __init__(self, document: OcrDocument) -> None:
        self.document = document

    def recognize(self, image: str, *, language: str) -> OcrDocument:
        assert image == "receipt.png"
        assert language == "eng"
        return self.document


class ApplicationTests(TestCase):
    def test_extract_builds_receipt_and_reconciles(self) -> None:
        with TemporaryDirectory() as directory:
            source = Path(directory) / "receipt.png"
            source.write_bytes(b"fake")
            document = OcrDocument(
                (
                    TextLine("Shop"),
                    TextLine("Tea 10.00"),
                    TextLine("Subtotal 10.00"),
                    TextLine("Tax 1.00"),
                    TextLine("Total 11.00"),
                ),
                88,
            )
            service = ReceiptExtractionService(FakePreprocessor(), FakeOcr(document))
            result = service.extract(source)
        self.assertEqual(result.merchant, "Shop")
        self.assertEqual(len(result.items), 1)
        self.assertEqual(result.warnings, ())
        self.assertEqual(result.to_dict()["items"][0]["amount"], "10.00")

    def test_extract_reports_quality_warnings(self) -> None:
        with TemporaryDirectory() as directory:
            source = Path(directory) / "receipt.png"
            source.write_bytes(b"fake")
            document = OcrDocument(
                (TextLine("Shop"), TextLine("Subtotal 10.00"), TextLine("Total 9.00")), 42
            )
            service = ReceiptExtractionService(FakePreprocessor(), FakeOcr(document))
            result = service.extract(source)
        self.assertEqual(
            set(result.warnings),
            {"no_line_items_detected", "low_ocr_confidence", "totals_do_not_reconcile"},
        )
