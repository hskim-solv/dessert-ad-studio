"""Compare decoded RGB bytes after a price-only edit of a lossless banner.

Run from the repository root: python evals/price_region_audit.py
No model, network, fonts or customer assets. The caller supplies an independently
approved half-open price rectangle (left, top, right, bottom), not an edit mask.
"""

from dataclasses import dataclass
from typing import NamedTuple


@dataclass(frozen=True)
class Frame:
    width: int
    height: int
    rgb: bytes

    def __post_init__(self):
        if min(self.width, self.height) <= 0 or len(self.rgb) != self.width * self.height * 3:
            raise ValueError("Invalid RGB frame dimensions")


class Audit(NamedTuple):
    changed_outside: int
    mismatched_price: int

    @property
    def accepted(self):
        return self == (0, 0)


def audit(original, candidate, box, approved_patch):
    """Count pixels, not channel differences. The patch must include the background."""
    if (original.width, original.height) != (candidate.width, candidate.height):
        raise ValueError("Canvas size changed")
    left, top, right, bottom = box
    if not (0 <= left < right <= original.width and 0 <= top < bottom <= original.height):
        raise ValueError("Price box is outside the canvas or empty")
    if (approved_patch.width, approved_patch.height) != (right - left, bottom - top):
        raise ValueError("Approved patch size mismatch")
    outside = inside = 0
    for y in range(original.height):
        for x in range(original.width):
            i = 3 * (y * original.width + x)
            actual = candidate.rgb[i : i + 3]
            if left <= x < right and top <= y < bottom:
                j = 3 * ((y - top) * approved_patch.width + x - left)
                inside += actual != approved_patch.rgb[j : j + 3]
            else:
                outside += actual != original.rgb[i : i + 3]
    return Audit(outside, inside)


def run():
    # Handwritten oracle: 8 -> 1. Editing only the new strokes leaves stale ink.
    box = (3, 1, 6, 6)
    old = [".......", "...###.", "...#.#.", "...###.", "...#.#.", "...###.", "......."]
    new = [".......", "....#..", "....#..", "....#..", "....#..", "....#..", "......."]

    def frame(rows):
        return Frame(
            len(rows[0]),
            len(rows),
            b"".join(b"RGB" if p == "#" else b"..." for row in rows for p in row),
        )

    original, correct, patch = frame(old), frame(new), frame([".#."] * 5)
    for label, image, expected in [
        ("approved", correct, (0, 0)),
        ("unchanged old price", original, (0, 12)),
        ("stale stroke", frame(new[:1] + ["...##.."] + new[2:]), (0, 1)),
    ]:
        result = audit(original, image, box, patch)
        print(label, result)
        if result != expected:
            raise AssertionError((label, result, expected))

    # Flip one channel at every location, including all four box edges.
    detected = 0
    for pixel in range(49):
        buf = bytearray(correct.rgb)
        buf[3 * pixel] ^= 1
        result = audit(original, Frame(7, 7, bytes(buf)), box, patch)
        if not result.accepted:
            detected += 1
    print(f"single-pixel changes detected: {detected}/49")
    if detected != 49:
        raise AssertionError("A modified pixel was accepted")
    for region in [(-1, 1, 2, 6), (3, 1, 3, 6), (3, 1, 7, 6)]:
        try:
            audit(original, correct, region, patch)
        except ValueError:
            continue
        raise AssertionError("Invalid region or patch accepted")


if __name__ == "__main__":
    run()
