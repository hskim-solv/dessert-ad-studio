"""Opt-in review of a fixed, protected area in two aligned BGR images."""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class Review:
    changed: int
    largest: int
    strong: int
    baseline: str
    opening: str
    decision: str
    box: tuple[int, int, int, int] | None


def inspect_product(before: np.ndarray, after: np.ndarray, protected_height: int) -> Review:
    """Review changes above a caller-defined price panel. No reference mask or OCR."""
    if (
        before.dtype != np.uint8
        or after.dtype != np.uint8
        or before.shape != after.shape
        or before.ndim != 3
        or before.shape[2] != 3
        or type(protected_height) is not int
        or not 0 < protected_height <= before.shape[0]
        or not before.shape[1]
    ):
        raise ValueError("expected same-size uint8 BGR inputs and a valid protected height")
    delta = cv2.absdiff(before[:protected_height], after[:protected_height])
    _, binary = cv2.threshold(delta.max(axis=2), 24, 255, cv2.THRESH_BINARY)
    changed = cv2.countNonZero(binary)
    # Isolated JPEG artefacts should count less than a single damaged patch.
    cleaned = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    # Opening removes thin high-contrast scratches as well as noise.
    _, high = cv2.threshold(delta.max(axis=2), 64, 255, cv2.THRESH_BINARY)
    largest, box = _largest(cleaned)
    strong, high_box = _largest(high)
    return Review(
        changed,
        largest,
        strong,
        "review" if changed >= 25 else "pass",
        "review" if largest >= 25 else "pass",
        "review" if largest >= 25 or strong >= 12 else "pass",
        box if largest >= 25 else high_box,
    )


def _largest(mask: np.ndarray):
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    biggest = max(stats[1:], key=lambda stat: stat[cv2.CC_STAT_AREA], default=None)
    if biggest is None:
        return 0, None
    return int(biggest[cv2.CC_STAT_AREA]), tuple(map(int, biggest[:4]))
