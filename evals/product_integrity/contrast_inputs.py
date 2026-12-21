"""Four new synthetic products. The protected area is fixed by the banner layout."""

from pathlib import Path

import cv2
import numpy as np

from dessert_ad_studio.banner_overlay import BannerCopy, create_banner_overlay

PRODUCTS = ("lemon tart", "waffle", "flan", "madeleine")


def paint(kind):
    canvas = np.full((640, 480, 3), (210, 231, 243), np.uint8)
    cv2.ellipse(canvas, (240, 221), (183, 95), 0, 0, 360, (178, 204, 219), -1)
    cv2.ellipse(canvas, (240, 213), (182, 94), 0, 0, 360, (245, 247, 245), -1)
    if kind == "lemon tart":
        cv2.ellipse(canvas, (240, 186), (135, 99), 0, 0, 360, (43, 109, 169), -1)
        cv2.ellipse(canvas, (240, 166), (135, 99), 0, 0, 360, (80, 157, 222), -1)
        cv2.ellipse(canvas, (240, 166), (119, 85), 0, 0, 360, (105, 222, 245), -1)
        for x, y in ((164, 189), (175, 207), (194, 214)):
            cv2.circle(canvas, (x, y), 13, (240, 246, 249), -1)
        cv2.ellipse(canvas, (315, 125), (25, 12), -32, 0, 360, (71, 151, 95), -1)
    elif kind == "waffle":
        cv2.rectangle(canvas, (107, 81), (380, 269), (48, 116, 172), -1)
        cv2.rectangle(canvas, (107, 67), (380, 255), (113, 186, 238), -1)
        for x in range(116, 351, 33):
            for y in range(76, 236, 30):
                cv2.rectangle(canvas, (x, y), (x + 23, y + 20), (55, 136, 204), -1)
                cv2.rectangle(canvas, (x + 3, y + 3), (x + 23, y + 20), (78, 154, 218), -1)
    elif kind == "flan":
        body = (132, 205, 247)
        cv2.fillConvexPoly(canvas, np.array([[154, 95], [326, 95], [358, 232], [122, 232]]), body)
        cv2.ellipse(canvas, (240, 232), (118, 40), 0, 0, 360, body, -1)
        cv2.ellipse(canvas, (240, 103), (89, 32), 0, 0, 360, (41, 86, 152), -1)
        cv2.ellipse(canvas, (196, 99), (25, 6), -12, 0, 360, (119, 163, 215), -1)
        cv2.line(canvas, (168, 139), (153, 214), (175, 233, 249), 9)
    elif kind == "madeleine":
        cv2.ellipse(canvas, (240, 168), (145, 95), -12, 0, 360, (63, 123, 189), -1)
        cv2.ellipse(canvas, (240, 156), (143, 94), -12, 0, 360, (107, 176, 233), -1)
        for i in range(-3, 4):
            cv2.ellipse(
                canvas,
                (240 + 32 * i, 157 - 7 * i),
                (9, 78 - 4 * i * i),
                -12,
                0,
                360,
                (69, 146, 209),
                -1,
            )
    else:
        raise ValueError(kind)
    return canvas


def make_banners(kind: str, folder: Path):
    outputs = []
    for tag, price in [("source", "7,900 KRW"), ("sale", "6,200 KRW")]:
        path = folder / f"{kind}-{tag}.png"
        if not cv2.imwrite(str(path), paint(kind)):
            raise OSError(path)
        copy = BannerCopy(kind.upper(), "Baked today", "Pick up at noon")
        result = create_banner_overlay(path, copy, price, folder)
        outputs.append(cv2.imread(str(result)))
    return tuple(outputs)


def scratch(image, line, step):
    mask = np.zeros(image.shape[:2], np.uint8)
    start, end = {"horizontal": ((207, 163), (270, 163)), "diagonal": ((207, 137), (270, 200))}[
        line
    ]
    cv2.line(mask, start, end, 255, thickness=1, lineType=cv2.LINE_8)
    out = image.copy()
    out[mask != 0] -= step
    return out
