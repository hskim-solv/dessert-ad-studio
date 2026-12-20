"""Original synthetic illustrations. No ground truth or detector imports."""

from pathlib import Path

import cv2
import numpy as np

from dessert_ad_studio.banner_overlay import BannerCopy, create_banner_overlay


def paint(product: str) -> np.ndarray:
    # BGR. All objects have material at the centre of the protected area.
    canvas = np.full((640, 480, 3), (216, 239, 250), np.uint8)
    cocoa = (52, 60, 98)
    cream = (226, 248, 255)
    jam = (87, 85, 206)
    cake = (110, 174, 225)
    cv2.ellipse(canvas, (240, 272), (166, 30), 0, 0, 360, (184, 209, 226), -1)
    cv2.ellipse(canvas, (240, 257), (170, 31), 0, 0, 360, cream, -1)
    if product == "cookie":
        cv2.circle(canvas, (240, 164), 111, cake, -1)
        for p in [(212, 94), (268, 199), (170, 140), (283, 105), (208, 217)]:
            cv2.circle(canvas, p, 13, cocoa, -1)
    elif product == "bar":
        cv2.rectangle(canvas, (103, 86), (377, 257), cocoa, -1)
        for x in range(114, 376, 66):
            cv2.rectangle(canvas, (x, 98), (x + 52, 245), (63, 76, 129), -1)
    elif product == "slice":
        cv2.rectangle(canvas, (108, 125), (369, 260), cake, -1)
        cv2.rectangle(canvas, (108, 194), (369, 221), cream, -1)
        cv2.rectangle(canvas, (108, 202), (369, 211), jam, -1)
        cv2.fillConvexPoly(canvas, np.array([[108, 125], [293, 59], [369, 125]]), cream)
        cv2.circle(canvas, (275, 73), 27, jam, -1)
        cv2.line(canvas, (275, 50), (289, 34), (83, 126, 64), 6)
    elif product == "macaron":
        for y in [137, 202]:
            cv2.ellipse(canvas, (240, y), (135, 60), 0, 0, 360, (175, 144, 232), -1)
        cv2.rectangle(canvas, (105, 151), (375, 189), jam, -1)
        cv2.rectangle(canvas, (111, 161), (369, 181), cream, -1)
    elif product == "cup":
        cv2.fillConvexPoly(
            canvas, np.array([[130, 102], [350, 102], [315, 268], [165, 268]]), (73, 125, 62)
        )
        cv2.ellipse(canvas, (240, 103), (112, 24), 0, 0, 360, cream, -1)
        cv2.ellipse(canvas, (240, 103), (95, 17), 0, 0, 360, cocoa, -1)
        cv2.circle(canvas, (240, 191), 37, (109, 174, 95), -1)
    elif product == "sandwich":
        cv2.rectangle(canvas, (102, 90), (378, 250), cocoa, -1)
        cv2.rectangle(canvas, (112, 130), (368, 210), (137, 160, 233), -1)
        for x in range(120, 377, 18):
            for y in [108, 230]:
                cv2.circle(canvas, (x, y), 4, cake, -1)
    else:
        raise ValueError(product)
    return canvas


def render(product: str, price: str, folder: Path) -> np.ndarray:
    path = folder / f"{product}-{price}.png"
    if not cv2.imwrite(str(path), paint(product)):
        raise OSError(path)
    banner = create_banner_overlay(
        path, BannerCopy(product.upper(), "From our bakery", "Pick up today"), price, folder
    )
    return cv2.imread(str(banner))


def jpeg(image: np.ndarray, quality: int) -> np.ndarray:
    ok, data = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ValueError("JPEG encode failed")
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def variants(product: str, folder: Path) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    before = render(product, "5,800 KRW", folder)
    edited = render(product, "4,200 KRW", folder)
    cut, scratch, fleck = (edited.copy() for _ in range(3))
    background = (216, 239, 250)
    cv2.rectangle(cut, (218, 153), (261, 191), background, -1)
    cv2.line(scratch, (194, 140), (271, 197), (27, 23, 21), 1)
    cv2.rectangle(fleck, (238, 166), (241, 169), (16, 19, 22), -1)
    return before, {
        "price_only": edited,
        "jpeg_80": jpeg(edited, 80),
        "jpeg_45": jpeg(edited, 45),
        "cut": cut,
        "scratch": jpeg(scratch, 80),
        "fleck": fleck,
    }
