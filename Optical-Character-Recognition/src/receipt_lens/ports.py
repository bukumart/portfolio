"""Interfaces at the application boundary."""

from pathlib import Path
from typing import Protocol, TypeVar

from receipt_lens.domain import OcrDocument

ImageOutT = TypeVar("ImageOutT", covariant=True)
ImageInT = TypeVar("ImageInT", contravariant=True)


class ImagePreprocessor(Protocol[ImageOutT]):
    def prepare(self, source: Path) -> ImageOutT: ...


class OcrEngine(Protocol[ImageInT]):
    def recognize(self, image: ImageInT, *, language: str) -> OcrDocument: ...
