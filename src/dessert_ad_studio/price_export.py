"""Opt-in checks for a deterministic export of a price-only banner edit."""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class ExportReview:
    output_changes: int
    draft_changes: int | None

    @property
    def decision(self) -> str:
        return "pass" if self.output_changes == self.draft_changes == 0 else "review"


def check_price_export(
    source: np.ndarray,
    delivered: np.ndarray,
    protected_height: int,
    *,
    jpeg_quality: int | None,
    draft: np.ndarray | None = None,
) -> ExportReview:
    """Compare aligned BGR images. None quality means a known lossless export.

    The draft is the trusted input to the encoder. Only it can witness changes
    erased by compression. The host must supply the actual profile and crop.
    """
    layers = (source, delivered) if draft is None else (source, delivered, draft)
    for image in layers:
        if (
            not isinstance(image, np.ndarray)
            or image.dtype != np.uint8
            or image.ndim != 3
            or image.shape[2] != 3
            or image.shape != source.shape
            or not image.shape[1]
        ):
            raise ValueError("expected aligned uint8 BGR images")
    if type(protected_height) is not int or not 0 < protected_height <= source.shape[0]:
        raise ValueError("invalid protected height")

    expected = source
    if jpeg_quality is not None:
        if type(jpeg_quality) is not int or not 1 <= jpeg_quality <= 100:
            raise ValueError("expected JPEG quality from 1 to 100")
        ok, encoded = cv2.imencode(".jpg", source, [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality])
        if not ok:
            raise ValueError("could not encode reference")
        expected = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
        if expected is None or expected.shape != source.shape:
            raise ValueError("could not decode reference")

    def changes(a: np.ndarray, b: np.ndarray) -> int:
        return int(np.count_nonzero(np.any(a[:protected_height] != b[:protected_height], axis=2)))

    return ExportReview(
        output_changes=changes(expected, delivered),
        draft_changes=None if draft is None else changes(source, draft),
    )
