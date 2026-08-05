from contextlib import redirect_stderr
from io import StringIO
from unittest import TestCase

from receipt_lens.cli import main


class CliTests(TestCase):
    def test_cli_returns_usage_error_for_missing_file(self) -> None:
        stderr = StringIO()
        with redirect_stderr(stderr):
            self.assertEqual(main(["missing.png"]), 2)
        self.assertIn("does not exist", stderr.getvalue())
