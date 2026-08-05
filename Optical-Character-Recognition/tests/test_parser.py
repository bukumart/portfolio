from decimal import Decimal
from unittest import TestCase

from receipt_lens.domain import OcrDocument, TextLine
from receipt_lens.parser import ReceiptParser, infer_currency, parse_amount


class ParserTests(TestCase):
    def test_parse_amount_common_locales(self) -> None:
        cases = (
            ("12.50", Decimal("12.50")),
            ("1,250.00", Decimal("1250.00")),
            ("1.250,00", Decimal("1250.00")),
            ("(5.00)", Decimal("-5.00")),
        )
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(parse_amount(raw), expected)

    def test_parser_separates_items_and_totals(self) -> None:
        document = OcrDocument(
            (
                TextLine("Corner Market", 98),
                TextLine("Coffee Beans 12.50", 91),
                TextLine("Subtotal 12.50", 93),
                TextLine("Tax 1.25", 90),
                TextLine("Grand Total USD 13.75", 96),
            ),
            93,
        )
        merchant, currency, items, totals = ReceiptParser().parse(document)
        self.assertEqual(merchant, "Corner Market")
        self.assertEqual(currency, "USD")
        self.assertEqual(items[0].description, "Coffee Beans")
        self.assertEqual(items[0].amount, Decimal("12.50"))
        self.assertEqual(totals.total, Decimal("13.75"))

    def test_currency_inference_is_case_insensitive(self) -> None:
        self.assertEqual(infer_currency("TOTAL Rp 20.000"), "IDR")
