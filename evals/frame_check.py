"""Check product frames against a separately specified effect in a fixed box.

Run python evals/frame_check.py. Optional stdout with --ppm is a pixel diagram.
AI-assisted synthetic fixtures, no game assets or model calls.
"""
import sys

from price_region_audit import Frame, audit

BG = "111e35"
COLORS = dict(zip(" bxgmwk", [BG, "6b9fbc", "acebfc", "16b6af", "69e3bd", "f4ffff", "edb158"]))
BOX = (27, 2, 38, 14)
PATTERN = [
    '      kkkkkk      ',
    '      kkkkkk      ',
    '     bxxxxxxb     ',
    '      b    b      ',
    '      b    b      ',
    '     bx    xb     ',
    '   bbx      xbb   ',
    '  bx          xb  ',
    ' bx  mmggggmm  xb ',
    ' bx gggggggggg xb ',
    'bx gwmmgggggggg xb',
    'bx gwmggggggggg xb',
    'bx gmmggggggggg xb',
    ' bx gggggggggg xb ',
    ' bx  gggggggg  xb ',
    '  bx          xb  ',
    '   bbxxxxxxxxbb   ',
    '     bbbbbbbb     ']
W, H = 40, 28


def source():
    pixels = [BG] * (W * H)
    for y, row in enumerate(PATTERN, 5):
        for x, symbol in enumerate(row, 8):
            pixels[y * W + x] = COLORS[symbol]
    return pixels


def candidate(original, case):
    """Local eight-frame fixture plus a matched clean / displaced pair."""
    pixels = original.copy()
    if case in (1, 3, 4, 6, 7, 8, 9):
        phase = case if case < 8 else 7
        x, y = 30 + phase % 4, 6 + phase % 3
        for offset in range(-3, 4):
            ink = COLORS["w" if abs(offset) < 2 else "k"]
            pixels[y * W + x + offset] = pixels[(y + offset) * W + x] = ink
    if case in (2, 3):
        pixels[5 * W + 15] = BG
    if case == 4:
        for y in range(14, 19):
            pixels[y * W + 8] = "ff685a"
    if case == 5:
        pixels[22 * W + 13:22 * W + 21] = [BG] * 8
    if case == 7:
        pixels[3 * W + 36] = "ff685a"
    if case == 9:
        pixels[3 * W + 36], pixels[7 * W + 30] = pixels[7 * W + 30], BG
    return pixels


# Hand-authored approval sheet: absolute top-lefts of a 7x7 stamp.
# Never infer placement or color from the candidate or its edit mask.
ORIGINS = (None, (28, 4), None, (30, 3), (27, 4), None, (29, 3), (30, 4), (30, 4), (30, 4))
STAMP = ("...k...", "...k...", "...w...", "kkwwwkk", "...w...", "...k...", "...k...")


def approved(case):
    patch = [BG] * (11 * 12)
    if ORIGINS[case] is not None:
        x0, y0 = ORIGINS[case]
        for y, row in enumerate(STAMP, y0 - 2):
            for x, symbol in enumerate(row, x0 - 27):
                if symbol != ".":
                    patch[y * 11 + x] = COLORS[symbol]
    return Frame(11, 12, bytes.fromhex("".join(patch)))


def frame(pixels):
    return Frame(W, H, bytes.fromhex("".join(pixels)))


def diagram(original, output, patch):
    """Input, output, changes. Green = authorized change, red = mismatch."""
    diff = []
    for i, (before, after) in enumerate(zip(original, output, strict=True)):
        y, x = divmod(i, W)
        expected = before
        if 27 <= x < 38 and 2 <= y < 14:
            j = 3 * ((y - 2) * 11 + x - 27)
            expected = patch.rgb[j:j + 3].hex()
        if after != expected:
            diff.append("ff394d")
        else:
            diff.append("51d9bd" if before != after else "263c55")
    panels = [frame(p).rgb for p in (original, output, diff)]
    stride = W * 3
    return [b"\xff\xff\xff".join(p[i:i + stride] for p in panels)
            for i in range(0, H * stride, stride)]


# Expected counts: all changes, protected changes, wrong pixels in effect box.
EXPECTED = ((0, 0, 0), (13, 0, 0), (1, 1, 0), (14, 1, 0), (18, 5, 0),
            (8, 8, 0), (13, 0, 0), (14, 0, 1), (13, 0, 0), (13, 0, 2))


def run(ppm=False):
    original = source()
    rows = []
    for case, expected in enumerate(EXPECTED):
        output = candidate(original, case)
        if case == 9 and sorted(output) != sorted(candidate(original, 8)):
            raise AssertionError("Matched pair must have identical color counts")
        patch = approved(case)
        result = audit(frame(original), frame(output), BOX, patch)
        changed = sum(a != b for a, b in zip(original, output, strict=True))
        if (changed, *result) != expected or result.accepted != (case in (0, 1, 6, 8)):
            raise AssertionError((case, changed, result, expected))
        if not ppm:
            print(case, changed, result.changed_outside, result.mismatched_price,
                  "pass" if result.accepted else "hold")
        elif case in (4, 7, 8, 9):
            if rows:
                rows.append(b"\xff" * len(rows[0]))
            rows.extend(diagram(original, output, patch))
    if ppm:
        header = f"P6\n{3 * W + 2} {len(rows)}\n255\n".encode()
        sys.stdout.buffer.write(header + b"".join(rows))


if __name__ == "__main__":
    run(sys.argv[1:] == ["--ppm"])
