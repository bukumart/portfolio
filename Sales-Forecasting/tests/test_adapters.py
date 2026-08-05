import tempfile
import unittest
from pathlib import Path

from branchcast.adapters import CsvSalesSource
from branchcast.domain import DataContractError


class CsvSalesSourceTest(unittest.TestCase):
    def test_calculates_net_sales_from_public_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sales.csv"
            path.write_text(
                "tenant_id,branch_id,sales_date,gross_sales,discounts,refunds,non_sales\n"
                "tenant-a,branch-1,2026-01-01,100,10,5,2\n",
                encoding="utf-8",
            )
            rows = CsvSalesSource(path).read()
        self.assertEqual(rows[0].net_sales, 83.0)

    def test_rejects_duplicate_business_key(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sales.csv"
            header = "tenant_id,branch_id,sales_date,gross_sales\n"
            path.write_text(header + "a,b,2026-01-01,10\n" + "a,b,2026-01-01,12\n", encoding="utf-8")
            with self.assertRaisesRegex(DataContractError, "duplicate"):
                CsvSalesSource(path).read()

    def test_rejects_non_finite_amount(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sales.csv"
            path.write_text(
                "tenant_id,branch_id,sales_date,gross_sales\n"
                "a,b,2026-01-01,nan\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(DataContractError, "finite"):
                CsvSalesSource(path).read()


if __name__ == "__main__":
    unittest.main()

