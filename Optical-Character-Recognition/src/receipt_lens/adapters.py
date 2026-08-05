"""Optional OpenCV and Tesseract adapters."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from receipt_lens.domain import OcrDocument, TextLine


class DependencyError(RuntimeError):
    pass


class OpenCvPreprocessor:
    """Decode and normalize image size and illumination without a GUI."""

    def prepare(self, source: Path) -> Any:
        try:
            import cv2
        except ImportError as exc:
            raise DependencyError(
                "Install OCR dependencies with: pip install 'receipt-lens[ocr]'"
            ) from exc
        image = cv2.imread(str(source), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"File is not a decodable image: {source}")
        height, width = image.shape[:2]
        if max(height, width) > 2400:
            scale = 2400 / max(height, width)
            image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        background = cv2.GaussianBlur(gray, (0, 0), sigmaX=25)
        normalized = cv2.divide(gray, background, scale=255)
        return cv2.threshold(normalized, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]


class TesseractOcrEngine:
    def recognize(self, image: Any, *, language: str) -> OcrDocument:
        try:
            import pytesseract
            from pytesseract import Output
        except ImportError as exc:
            raise DependencyError(
                "Install OCR dependencies with: pip install 'receipt-lens[ocr]'"
            ) from exc
        data = pytesseract.image_to_data(
            image, lang=language, config="--psm 6", output_type=Output.DICT
        )
        grouped: dict[tuple[int, int, int], list[tuple[str, float]]] = defaultdict(list)
        confidences: list[float] = []
        for index, token in enumerate(data["text"]):
            token = token.strip()
            confidence = float(data["conf"][index])
            if token and confidence >= 0:
                key = (data["block_num"][index], data["par_num"][index], data["line_num"][index])
                grouped[key].append((token, confidence))
                confidences.append(confidence)
        lines = tuple(
            TextLine(
                " ".join(token for token, _ in words),
                sum(conf for _, conf in words) / len(words),
            )
            for words in grouped.values()
        )
        mean = sum(confidences) / len(confidences) if confidences else None
        return OcrDocument(lines, mean)
