"""AI-assisted numerical JPEG perturbation test on synthetic grayscale buffers.

Run python codec_check.py with Pillow. No photographs or model calls.
False positives and missed defects are reported separately. This is a toy
sensitivity check, not a measurement on customer data. No threshold is tuned.
"""
from io import BytesIO
from itertools import product

from PIL import Image, __version__


def sample(offset, damaged):
    buf = bytearray()
    for y, x in product(range(64), repeat=2):
        value = 60 if (x - 30 - offset) ** 2 + (y - 29) ** 2 < 16 ** 2 else 219
        if damaged and 29 <= x < 36 and 27 <= y < 32:
            value += 35
        buf.append(value)
    return bytes(buf)


def roundtrip(data, quality):
    stream = BytesIO()
    Image.frombytes("L", (64, 64), data).save(stream, "JPEG", quality=quality)
    stream.seek(0)
    with Image.open(stream) as decoded:
        return decoded.tobytes()


def changed(ref, actual, threshold):
    if len(ref) != len(actual):
        raise ValueError("Mismatched buffers")
    return sum(abs(x - y) > threshold for x, y in zip(ref, actual))


if __name__ == "__main__":
    print("Pillow", __version__)
    if changed(sample(0, False), sample(0, True), 20) != 35:
        raise RuntimeError("Defect fixture changed")
    for q in (45, 75, 95):
        for tolerance in (0, 20, 40):
            fp = fn = 0
            for offset in range(8):
                ref = sample(offset, False)
                clean = roundtrip(ref, q)
                defect = roundtrip(sample(offset, True), q)
                fp += changed(ref, clean, tolerance) >= 10
                fn += changed(ref, defect, tolerance) < 10
            print(f"quality={q} tolerance={tolerance} false_alarm={fp}/8 missed={fn}/8")
