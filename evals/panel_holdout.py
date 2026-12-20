"""Offline sensitivity check for local panel damage and stale price ink.

Run from the repository root with Python 3.11+, Pillow, NumPy and
opencv-python-headless==4.11.0.86:
    python -m evals.panel_holdout
    python -m unittest evals.test_panel_holdout

All fixtures are programmatic. The label map is independent of the detector.
This toy case assumes aligned BGR arrays and a fixed price template. It
cannot establish OCR quality, production recall, or customer approval.
"""

from collections import Counter
import json

import cv2 as cv
import numpy as np
from PIL import Image, ImageChops

DEVELOPMENT = ["cup-01", "cup-02", "cup-03", "cup-04"]
EVALUATION = ["box-01", "box-02", "box-03", "box-04", "jar-01", "jar-02", "jar-03", "jar-04"]
LABELS = {
    "standard": "allow",
    "light_shift": "allow",
    "price_ghost": "hold",
    "lower_damage": "hold",
    "missing_price": "hold",
    "faint_residue": "hold",
    "small_chip": "hold",
}
EXTRA = {"drifted_layout": "allow", "micro_nick": "hold"}
EARLIER = {"pixel_delta": 18, "min_area": 70, "ink_delta": 22, "min_price_iou": 0.91}
CANDIDATE = {"pixel_delta": 18, "min_area": 28, "ink_delta": 9, "min_price_iou": 0.91}


def bgr(hexcode):
    return tuple(bytes.fromhex(hexcode)[::-1])


TONES = ["DE7453", "567C72", "6C6897", "BE8442"]


def label(canvas, text, xy, color, scale=0.56, width=1):
    cv.putText(canvas, text, xy, cv.FONT_HERSHEY_SIMPLEX, scale, bgr(color), width, cv.LINE_AA)


def render(product, variant):
    form, number = product.split("-")
    if form not in {"cup", "box", "jar"} or number not in {"01", "02", "03", "04"}:
        raise ValueError("unknown product")
    if variant not in {"before", *LABELS, *EXTRA}:
        raise ValueError("unknown variant")
    k = int(number) - 1
    bg = "FFF8EA"
    c = "263D3A"
    ac = TONES[k]
    face = np.full((224, 384, 3), bgr(bg), dtype=np.uint8)
    cv.rectangle(face, (0, 0), (209, 223), bgr("E9E4D2"), -1)
    x = 102 + [-4, 3, -1, 5][k]
    cv.ellipse(face, (x, 183), (75, 12), 0, 0, 360, bgr("D1CBB7"), -1)
    if form == "cup":
        cv.fillConvexPoly(
            face, np.int32([[x - 60, 65], [x + 60, 65], [x + 45, 178], [x - 45, 178]]), bgr(ac)
        )
        cv.ellipse(face, (x, 65), (60, 11), 0, 0, 360, bgr("FAEFCC"), -1)
        cv.ellipse(face, (x, 65), (47, 8), 0, 0, 360, bgr("694632"), -1)
    elif form == "jar":
        cv.rectangle(face, (x - 38, 40), (x + 38, 95), bgr(ac), -1)
        cv.rectangle(face, (x - 45, 36), (x + 45, 58), bgr(c), -1)
        cv.rectangle(face, (x - 53, 82), (x + 53, 176), bgr(ac), -1)
        cv.ellipse(face, (x, 82), (53, 16), 0, 180, 360, bgr(ac), -1)
        cv.ellipse(face, (x, 176), (53, 8), 0, 0, 180, bgr(ac), -1)
        cv.line(face, (x - 44, 86), (x - 44, 166), bgr("F4D6AF"), 3)
    else:
        cv.rectangle(face, (x - 55, 45), (x + 50, 178), bgr(ac), -1)
        cv.fillConvexPoly(
            face, np.int32([[x - 55, 45], [x - 40, 34], [x + 66, 34], [x + 50, 45]]), bgr("AF9C78")
        )
        cv.fillConvexPoly(
            face, np.int32([[x + 50, 45], [x + 66, 34], [x + 66, 166], [x + 50, 178]]), bgr(c)
        )
    cv.circle(face, (x, 111), 30, bgr("FFF1D8"), -1, cv.LINE_AA)
    cv.circle(face, (x, 111), 23, bgr(c), 1, cv.LINE_AA)
    label(face, "P" + number, (x - 16, 117), c, 0.55, 2)
    label(face, "STUDIO  /  0" + str(k + 1), (231, 34), c, 0.42)
    label(face, form.upper(), (229, 78), c, 0.93, 2)
    label(face, "LIMITED BATCH", (231, 106), c, 0.42)
    cv.line(face, (230, 129), (363, 129), bgr(ac), 2)
    price = "9,800" if variant == "before" else "6,500"
    if variant != "missing_price":
        label(face, price, (234 if variant == "drifted_layout" else 233, 184), c, 1.08, 2)
    if variant in {"price_ghost", "faint_residue"}:
        label(
            face, "9,800", (280, 203), "775248" if variant == "price_ghost" else "F2EBDD", 0.54, 2
        )
    if variant == "lower_damage":
        cv.rectangle(face, (x + 32, 143), (x + 61, 172), bgr("E9E4D2"), -1)
    if variant == "micro_nick":
        cv.rectangle(face, (x - 19, 151), (x - 16, 154), bgr("E9E4D2"), -1)
    if variant == "small_chip":
        cv.rectangle(face, (x - 19, 151), (x - 14, 156), bgr("E9E4D2"), -1)
    if variant == "light_shift":
        face = cv.subtract(face, (2, 2, 2, 0))
    return face


def expected_ink():
    ink = np.zeros((66, 140), dtype=np.uint8)
    cv.putText(ink, "6,500", (5, 39), cv.FONT_HERSHEY_SIMPLEX, 1.08, 255, 2, cv.LINE_AA)
    return ink > 28


def inspect(before, after, rule):
    if before.dtype != np.uint8 or after.dtype != np.uint8:
        raise ValueError("Expected uint8 inputs")
    if before.shape != (224, 384, 3) or before.shape != after.shape:
        raise ValueError("Expected aligned 384x224 BGR pair")
    delta = np.max(cv.absdiff(before, after), axis=2)
    changed = (delta > rule["pixel_delta"]).astype("uint8")
    changed[145:211, 228:368] = 0
    count, _, stats, _ = cv.connectedComponentsWithStats(changed, connectivity=8)
    largest = int(stats[1:, cv.CC_STAT_AREA].max()) if count > 1 else 0
    region = cv.cvtColor(after[145:211, 228:368], cv.COLOR_BGR2GRAY)
    ink = region.astype(float) < np.median(region) - rule["ink_delta"]
    ideal = expected_ink()
    iou = np.count_nonzero(ideal & ink) / np.count_nonzero(ideal | ink)
    failed = []
    if largest >= rule["min_area"]:
        failed.append("outside_component")
    if iou < rule["min_price_iou"]:
        failed.append("price_pattern")
    return {
        "judgment": "hold" if failed else "allow",
        "largest_area": largest,
        "price_iou": round(iou, 5),
        "signals": failed,
    }


def top_match(before, after):
    """In-memory version of the existing top 55% RGB pixel comparison."""
    top = max(1, int(before.shape[0] * 0.55))
    ref = Image.fromarray(cv.cvtColor(before[:top], cv.COLOR_BGR2RGB))
    out = Image.fromarray(cv.cvtColor(after[:top], cv.COLOR_BGR2RGB))
    gray = ImageChops.difference(ref, out).convert("L")
    return round(gray.histogram()[0] / (gray.width * gray.height), 6)


def observations():
    """Yield the two sets separately. Each product is reused across conditions."""
    for split, products, labels in (
        ("development", DEVELOPMENT, LABELS),
        ("evaluation", EVALUATION, {**LABELS, **EXTRA}),
    ):
        for product in products:
            before = render(product, "before")
            for variant, expected in labels.items():
                after = render(product, variant)
                old = inspect(before, after, EARLIER)
                new = inspect(before, after, CANDIDATE)
                ratio = top_match(before, after)
                yield dict(
                    split=split,
                    product=product,
                    variant=variant,
                    expected=expected,
                    top55="allow" if ratio >= 0.99 else "hold",
                    ratio=ratio,
                    review=old["judgment"],
                    candidate=new["judgment"],
                    area=new["largest_area"],
                    iou=new["price_iou"],
                    signals="|".join(new["signals"]),
                )


def summarize(rows):
    totals = {}
    for method in ("top55", "review", "candidate"):
        counts = Counter((x["expected"], x[method]) for x in rows)
        totals[method] = dict(
            clean=counts["allow", "allow"] + counts["allow", "hold"],
            defects=counts["hold", "hold"] + counts["hold", "allow"],
            false_holds=counts["allow", "hold"],
            misses=counts["hold", "allow"],
        )
    totals["candidate_errors"] = dict(
        Counter(r["variant"] for r in rows if r["expected"] != r["candidate"])
    )
    return totals


if __name__ == "__main__":
    rows = list(observations())
    print(
        json.dumps(
            {
                part: summarize([r for r in rows if r["split"] == part])
                for part in ("development", "evaluation")
            },
            indent=2,
        )
    )
