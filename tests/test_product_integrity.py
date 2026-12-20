"""Requires the optional OpenCV dependency used by the inspection demo."""

import numpy as np
import pytest

pytest.importorskip("cv2")

from dessert_ad_studio.product_integrity import inspect_product  # noqa: E402


def test_allow_panel_and_review_damage():
    image = np.zeros((60, 80, 3), np.uint8)
    edited = image.copy()
    edited[30:, :] = 255
    assert inspect_product(image, edited, 30).decision == "pass"
    edited[4:10, 5:12] = 48
    result = inspect_product(image, edited, 30)
    assert (result.decision, result.largest, result.box) == ("review", 42, (5, 4, 7, 6))


def test_strong_thin_defect_can_be_erased_by_opening():
    image = np.zeros((40, 40, 3), np.uint8)
    edited = image.copy()
    edited[9, 5:17, 1] = 65
    result = inspect_product(image, edited, 40)
    assert result.baseline == result.opening == "pass"
    assert result.strong == 12
    assert result.decision == "review"
    edited[9, 5, 1] = 64
    assert inspect_product(image, edited, 40).decision == "pass"


def test_scattered_noise():
    image = np.zeros((40, 40, 3), np.uint8)
    edited = image.copy()
    edited[::3, ::3] = 255
    result = inspect_product(image, edited, 40)
    assert result.baseline == "review"
    assert result.decision == "pass"


@pytest.mark.parametrize("height", [0, 3, -1, False, 1.5])
def test_no_silent_empty_check(height):
    image = np.zeros((2, 3, 3), np.uint8)
    with pytest.raises(ValueError):
        inspect_product(image, image, height)


@pytest.mark.parametrize(
    "other", [np.zeros((3, 3, 3)), np.zeros((2, 2, 3), np.uint8), np.zeros((2, 3), np.uint8)]
)
def test_incompatible_images(other):
    with pytest.raises(ValueError):
        inspect_product(np.zeros((2, 3, 3), np.uint8), other, 2)
