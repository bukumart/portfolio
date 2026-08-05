"""Headless command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from receipt_lens.adapters import DependencyError, OpenCvPreprocessor, TesseractOcrEngine
from receipt_lens.application import InputValidationError, ReceiptExtractionService
from receipt_lens.parser import ReceiptParser


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Extract structured data from a receipt image.")
    parser.add_argument("image", type=Path, help="JPEG, PNG, TIFF, or WebP receipt image")
    parser.add_argument("--language", default="eng", help="Installed Tesseract language code")
    parser.add_argument("--decimal-separator", choices=("auto", ".", ","), default="auto")
    parser.add_argument("--output", type=Path, help="Write JSON to this file instead of stdout")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    service = ReceiptExtractionService(
        OpenCvPreprocessor(),
        TesseractOcrEngine(),
        ReceiptParser(decimal_separator=args.decimal_separator),
    )
    try:
        receipt = service.extract(args.image, language=args.language)
        payload = json.dumps(receipt.to_dict(), indent=2, ensure_ascii=False) + "\n"
        if args.output:
            args.output.write_text(payload, encoding="utf-8")
        else:
            sys.stdout.write(payload)
        return 0
    except (InputValidationError, DependencyError, ValueError) as exc:
        print(f"receipt-lens: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
