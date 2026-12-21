# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy==2.2.6", "opencv-python-headless==4.12.0.88", "Pillow==11.3.0", "openai==2.14.0"]
# ///
"""Paired image audit. An output-only detector never sees a labelled or clean counterpart."""

import argparse
import json
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from dessert_ad_studio.price_export import check_price_export  # noqa: E402
from dessert_ad_studio.product_integrity import inspect_product  # noqa: E402

HEIGHT = 352
PROFILES = {"png": None, "jpeg80": 80, "jpeg45": 45}
STEPS = (1, 6, 18)
METHODS = ("original", "matched", "with_draft")
LINES = ("horizontal", "diagonal")


def encoded(image, quality):
    options = [] if quality is None else [cv2.IMWRITE_JPEG_QUALITY, quality]
    ok, data = cv2.imencode(".png" if quality is None else ".jpg", image, options)
    if not ok:
        raise ValueError("could not encode fixture")
    return data.tobytes(), cv2.imdecode(data, cv2.IMREAD_COLOR)


def inspect(source, delivery, quality, draft):
    old = inspect_product(source, delivery, HEIGHT)
    matched = check_price_export(source, delivery, HEIGHT, jpeg_quality=quality)
    full = check_price_export(source, delivery, HEIGHT, jpeg_quality=quality, draft=draft)
    return dict(
        original=old.decision,
        matched="review" if matched.output_changes else "pass",
        with_draft=full.decision,
        output_changes=matched.output_changes,
        draft_changes=full.draft_changes,
    )


def summary(rows):
    """An alert on a damaged output does not distinguish it from a rejected control."""
    if any(r[key] not in {"pass", "review"} for r in rows for key in METHODS):
        raise ValueError("unknown decision")
    result = {}
    for profile in PROFILES:
        subset = [row for row in rows if row["profile"] == profile]
        controls = {r["product"]: r for r in subset if not r["step"]}
        damage = [r for r in subset if r["step"]]
        cells = {(r["product"], r["line"], r["step"]) for r in damage}
        required = {(name, line, step) for name in controls for line in LINES for step in STEPS}
        if len(subset) != 28 or len(controls) != 4 or cells != required:
            raise ValueError("missing or repeated sample")
        panel = dict(clean=len(controls), damaged=len(damage))
        for method in METHODS:
            panel[method] = dict(
                false_holds=sum(r[method] == "review" for r in controls.values()),
                misses=sum(r[method] == "pass" for r in damage),
                missed_despite_difference=sum(
                    r[method] == "pass" and not r["same_crop"] for r in damage
                ),
                separated=sum(
                    r[method] == "review" and controls[r["product"]][method] == "pass"
                    for r in damage
                ),
            )
        panel["same_crop"] = sum(r["same_crop"] for r in damage)
        panel["same_file"] = sum(r["same_file"] for r in damage)
        panel["same_file_by_step"] = {
            str(step): sum(r["same_file"] for r in damage if r["step"] == step) for step in STEPS
        }
        result[profile] = panel
    if len(rows) != 84:
        raise ValueError("unexpected sample count")
    return result


def save_pair(path, clean, damaged, out_clean, out_damaged):
    # Absolute pixel differences are amplified for display, never for inference.
    for title, a, b in [("before", clean, damaged), ("after", out_clean, out_damaged)]:
        delta = cv2.absdiff(a[:HEIGHT], b[:HEIGHT])
        image = np.hstack((a[:HEIGHT], b[:HEIGHT], cv2.convertScaleAbs(delta, alpha=12)))
        if not cv2.imwrite(str(path / f"{title}.png"), image):
            raise OSError(path)


def evaluate(folder, out=None):
    from contrast_inputs import PRODUCTS, make_banners, scratch

    rows = []
    wrong_profile = []
    saved = None
    for product in PRODUCTS:
        source, clean = make_banners(product, folder)
        if not np.array_equal(source[:HEIGHT], clean[:HEIGHT]) or np.array_equal(source, clean):
            raise ValueError("price-only control invalid")
        for profile, q in PROFILES.items():
            raw, decoded = encoded(clean, q)
            control = inspect(source, decoded, q, clean)
            rows.append(dict(product=product, profile=profile, line=None, step=0, **control))
            if q == 45:
                mismatch = check_price_export(source, decoded, HEIGHT, jpeg_quality=80, draft=clean)
                wrong_profile.append(dict(product=product, decision=mismatch.decision))
            for line in LINES:
                for step in STEPS:
                    draft = scratch(clean, line, step)
                    delta = cv2.absdiff(clean, draft)
                    if (
                        np.count_nonzero(delta) != 64 * 3
                        or not np.all(delta[delta != 0] == step)
                        or np.any(delta[HEIGHT:])
                        or not np.all(clean >= draft)
                    ):
                        raise ValueError("invalid scratch")
                    damaged_raw, delivery = encoded(draft, q)
                    verdicts = inspect(source, delivery, q, draft)
                    same_file = raw == damaged_raw
                    same_crop = np.array_equal(decoded[:HEIGHT], delivery[:HEIGHT])
                    rows.append(
                        dict(
                            product=product,
                            profile=profile,
                            line=line,
                            step=step,
                            same_file=same_file,
                            same_crop=same_crop,
                            **verdicts,
                        )
                    )
                    if out and same_file and saved is None:
                        save_pair(out, clean, draft, decoded, delivery)
                        saved = [product, profile, line, step]
    report = dict(scores=summary(rows), wrong_profile=wrong_profile)
    if out:
        record = dict(**report, rows=rows, example=saved)
        (out / "cases.json").write_text(json.dumps(record, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(evaluate(Path(tmp), args.out), indent=2))
