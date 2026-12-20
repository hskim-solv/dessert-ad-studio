"""Check a price against an independent order, even if the approved patch is wrong.

Run: python evals/price_readback.py
AI-authored synthetic regression for exact, lossless seven-segment RGB cells.
No general OCR, model calls, customer assets or production integration.
"""

from itertools import product

from price_region_audit import Frame, audit

INK = b"\x00\x00\x00"
PAPER = b"\xff\xff\xff"
# Each 3x5 cell has seven possible ink sites in row-major order.
SITES = (1, 3, 5, 7, 9, 11, 13)
DIGITS = {
    "1110111": "0",
    "0010010": "1",
    "1011101": "2",
    "1011011": "3",
    "0111010": "4",
    "1101011": "5",
    "1101111": "6",
    "1010010": "7",
    "1111111": "8",
    "1111011": "9",
}


def read_price(patch: Frame) -> str | None:
    """Return no reading on unknown ink, background marks or partial cells."""
    if patch.height != 5 or patch.width % 3:
        return None
    digits = []
    for left in range(0, patch.width, 3):
        bits = []
        for site in range(15):
            row, col = divmod(site, 3)
            i = 3 * (row * patch.width + left + col)
            pixel = patch.rgb[i : i + 3]
            if site in SITES:
                if pixel not in (INK, PAPER):
                    return None
                bits.append("1" if pixel == INK else "0")
            elif pixel != PAPER:
                return None
        digit = DIGITS.get("".join(bits))
        if digit is None:
            return None
        digits.append(digit)
    return "".join(digits)


def decision(original, candidate, box, approved_patch, order_price):
    """The caller supplies canonical ASCII digits from a separate trusted order."""
    result = audit(original, candidate, box, approved_patch)
    if not result.accepted:
        return "hold: pixel difference"
    # The audit established exact equality of the candidate crop and patch.
    reading = read_price(approved_patch)
    if reading is None:
        return "hold: unreadable"
    if reading != order_price:
        return "hold: order mismatch"
    return "pass"


# Hand-drawn test fixtures, independent of the decoder table and site indices.
GLYPHS = (
    ".#./#.#/.../#.#/.#.",
    ".../..#/.../..#/...",
    ".#./..#/.#./#../.#.",
    ".#./..#/.#./..#/.#.",
    ".../#.#/.#./..#/...",
    ".#./#../.#./..#/.#.",
    ".#./#../.#./#.#/.#.",
    ".#./..#/.../..#/...",
    ".#./#.#/.#./#.#/.#.",
    ".#./#.#/.#./..#/.#.",
)


def fixture(label):
    rows = zip(*(GLYPHS[int(d)].split("/") for d in label), strict=True)
    pixels = "".join("".join(row) for row in rows)
    return Frame(3 * len(label), 5, b"".join(INK if p == "#" else PAPER for p in pixels))


def banner(patch, product=b"RGB"):
    stride = 3 * patch.width
    rows = [product + patch.rgb[i : i + stride] for i in range(0, len(patch.rgb), stride)]
    return Frame(patch.width + 1, patch.height, b"".join(rows))


def check(actual, expected):
    if actual != expected:
        raise AssertionError((actual, expected))


def check_cells():
    oracle = {glyph.replace("/", ""): str(d) for d, glyph in enumerate(GLYPHS)}
    check(len(oracle), 10)
    for cells in product(".#", repeat=15):
        patch = Frame(3, 5, b"".join(INK if c == "#" else PAPER for c in cells))
        check(read_price(patch), oracle.get("".join(cells)))
    print("binary cells checked: 32768 (10 valid)")


def run():
    check_cells()
    original = banner(fixture("88888"))
    box = (1, 0, 16, 5)
    target = "56200"
    controls = [target] + [str(d) * 5 for d in range(10)]
    for price in controls:
        patch = fixture(price)
        check(decision(original, banner(patch), box, patch, price), "pass")
    print(f"clean false holds: 0/{len(controls)}")

    errors = []
    for i, old in enumerate(target):
        for digit in "0123456789":
            if digit != old:
                errors.append(target[:i] + digit + target[i + 1 :])
    check(len(set(errors)), 45)
    baseline = missed = 0
    for wrong in errors:
        patch = fixture(wrong)
        check(read_price(patch), wrong)
        image = banner(patch)
        baseline += audit(original, image, box, patch).accepted
        verdict = decision(original, image, box, patch, target)
        missed += verdict == "pass"
        check(verdict, "hold: order mismatch")
        if wrong == "56208":
            print(f"order={target} approved=output={wrong} pixel=pass combined={verdict}")
    print(f"wrong prices missed: pixel={baseline}/45 combined={missed}/45")
    check((baseline, missed), (45, 0))

    good = fixture(target)
    for image in (banner(good, b"RGX"), banner(fixture("56208"))):
        check(decision(original, image, box, good, target), "hold: pixel difference")
    print("product or price pixel damage held: 2/2")

    for data in (INK + good.rgb[3:], PAPER + b"abc" + good.rgb[6:], PAPER * 75):
        patch = Frame(15, 5, data)
        check(decision(original, banner(patch), box, patch, target), "hold: unreadable")
    print("unreadable held: 3/3")


if __name__ == "__main__":
    run()
