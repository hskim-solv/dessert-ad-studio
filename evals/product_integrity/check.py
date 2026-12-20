# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy==2.2.6", "opencv-python-headless==4.12.0.88", "Pillow==11.3.0", "openai==2.14.0"]
# ///
"""Run from repository root. Never replace an earlier evidence directory."""

import argparse
import hashlib
import json
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from inputs import variants  # noqa: E402

from dessert_ad_studio import product_integrity as integrity  # noqa: E402


def save(path, array):
    if not cv2.imwrite(str(path), array):
        raise OSError(path)


def sheet(before, images, verdicts, destination):
    """Show actual files, including the price panel excluded from scoring."""
    damaged = images["cut"]
    diff = cv2.absdiff(before, damaged)
    review = verdicts["cut"]
    if review.box:
        x, y, w, h = review.box
        cv2.rectangle(diff, (x - 5, y - 5), (x + w + 5, y + h + 5), (90, 195, 255), 3)
    cv2.line(diff, (0, 352), (479, 352), (140, 140, 140), 2)
    canvas = np.full((782, 1660, 3), (249, 250, 252), np.uint8)
    ink, green, red = (66, 46, 30), (87, 111, 19), (42, 58, 193)

    def label(text, point, scale=0.73, color=ink, thickness=2):
        cv2.putText(
            canvas, text, point, cv2.FONT_HERSHEY_SIMPLEX, scale, color, thickness, cv2.LINE_AA
        )

    label("Product integrity   /   price edit", (40, 54), 1.1)
    label("SYNTHETIC  /  HELD-OUT PRODUCT  /  SLICE", (1080, 52), 0.68, ink, 1)
    items = [
        ("01   Source", before, "5,800 KRW", ink),
        (
            "02   Price only",
            images["price_only"],
            f"4,200 KRW    {verdicts['price_only'].decision.upper()}",
            green,
        ),
        ("03   Missing patch", damaged, f"4,200 KRW    {review.decision.upper()}", red),
        ("04   Absolute difference", diff, f"Largest region    {review.largest:,} px", ink),
    ]
    for i, (title, frame, footer, color) in enumerate(items):
        left = 40 + 401 * i
        label(title, (left, 117))
        canvas[140:644, left : left + 378] = cv2.resize(
            frame, (378, 504), interpolation=cv2.INTER_AREA
        )
        label(footer, (left, 686), 0.73, color)
    label(
        "Scored above the gray line only. Gold box marks the largest connected change. Price text is outside the check.",
        (40, 748),
        0.74,
        ink,
        1,
    )
    save(destination, canvas)


def score(rows, key):
    ok = [r for r in rows if r["expected"] == "pass"]
    bad = [r for r in rows if r["expected"] == "review"]
    return {
        "false_review": [sum(r[key] != "pass" for r in ok), len(ok)],
        "missed_defect": [sum(r[key] != "review" for r in bad), len(bad)],
    }


def evaluate(out: Path, development_only: bool):
    source = HERE / "acceptance.json"
    contract = json.loads(source.read_text())
    all_ids = contract["dev"] + contract["evaluation"]
    if len(set(all_ids)) != len(all_ids):
        raise ValueError("duplicate product across splits")
    rows, scores = [], {}
    for split in ["dev"] if development_only else ["dev", "evaluation"]:
        split_rows = []
        for name in contract[split]:
            with tempfile.TemporaryDirectory() as folder:
                before, cases = variants(name, Path(folder))
            if set(cases) != set(contract["expected"]):
                raise ValueError("incomplete set of variants")
            verdicts = {}
            for case, image in cases.items():
                # The detector gets only pixels and a fixed panel boundary.
                review = integrity.inspect_product(before, image, 352)
                verdicts[case] = review
                split_rows.append(
                    dict(
                        split=split,
                        product=name,
                        variant=case,
                        expected=contract["expected"][case],
                        **asdict(review),
                    )
                )
            if out:
                d = out / split / name
                d.mkdir(parents=True)
                save(d / "source.png", before)
                for case, image in cases.items():
                    save(d / f"{case}.png", image)
                if name == "slice":
                    sheet(before, cases, verdicts, out / "evidence.png")
        rows.extend(split_rows)
        scores[split] = {k: score(split_rows, k) for k in ("baseline", "opening", "decision")}
    print(json.dumps(scores, indent=2))
    if out:

        def digest(p):
            return hashlib.sha256(p.read_bytes()).hexdigest()

        record = {
            "source_sha256": {
                p.name: digest(p)
                for p in (source, HERE / "inputs.py", HERE / "check.py", Path(integrity.__file__))
            },
            "opencv": cv2.__version__,
            "numpy": np.__version__,
            "scores": scores,
            "cases": rows,
        }
        (out / "raw.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dev", action="store_true")
    parser.add_argument("--out", type=Path, help="new directory to retain PNG inputs and judgments")
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)
    evaluate(args.out, args.dev)
