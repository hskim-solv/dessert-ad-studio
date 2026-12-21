import cv2
import numpy as np
import pytest

from dessert_ad_studio.price_export import check_price_export
from dessert_ad_studio.product_integrity import inspect_product


def frames():
    source = np.full((64, 72, 3), 140, np.uint8)
    draft = source.copy()
    draft[48:] = 60
    return source, draft


def test_low_contrast_same_price_panel():
    source, draft = frames()
    clean = check_price_export(source, draft, 32, jpeg_quality=None, draft=draft)
    assert clean.decision == "pass"
    draft[31, 4:27] -= 1
    assert inspect_product(source, draft, 32).decision == "pass"
    observed = check_price_export(source, draft, 32, jpeg_quality=None, draft=draft)
    assert observed.output_changes == observed.draft_changes == 23
    assert observed.decision == "review"


def test_no_draft_is_not_evidence_of_unchanged_product():
    source, draft = frames()
    observed = check_price_export(source, draft, 32, jpeg_quality=None)
    assert observed.output_changes == 0 and observed.draft_changes is None
    assert observed.decision == "review"


def test_erased_defect_and_altered_output_are_both_held():
    source, draft = frames()

    def encode(a):
        ok, raw = cv2.imencode(".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, 45])
        assert ok
        return cv2.imdecode(raw, cv2.IMREAD_COLOR)

    delivered = encode(draft)
    assert (
        check_price_export(source, delivered, 32, jpeg_quality=45, draft=draft).decision == "pass"
    )
    damaged = draft.copy()
    damaged[3, 4] -= 1
    assert np.array_equal(delivered, encode(damaged))
    erased = check_price_export(source, delivered, 32, jpeg_quality=45, draft=damaged)
    assert (erased.output_changes, erased.draft_changes, erased.decision) == (0, 1, "review")
    delivered[7, 6, 0] += 1
    tampered = check_price_export(source, delivered, 32, jpeg_quality=45, draft=draft)
    assert (tampered.output_changes, tampered.draft_changes, tampered.decision) == (1, 0, "review")


@pytest.mark.parametrize("quality", [0, -1, 101, True, "45", 45.5])
def test_reject_bad_profile(quality):
    source, draft = frames()
    with pytest.raises(ValueError):
        check_price_export(source, draft, 32, jpeg_quality=quality)


@pytest.mark.parametrize("height", [0, -1, 65, True, 1.0])
def test_check_boundary(height):
    source, draft = frames()
    with pytest.raises(ValueError):
        check_price_export(source, draft, height, jpeg_quality=None)


def test_no_implicit_conversion_or_broadcasting():
    source, draft = frames()
    for bad in [
        draft[..., 0],
        draft[:, :0],
        draft.astype(np.float32),
        draft[:1],
        draft[..., 0:1],
        [],
    ]:
        with pytest.raises(ValueError):
            check_price_export(source, draft, 32, jpeg_quality=None, draft=bad)
        with pytest.raises(ValueError):
            check_price_export(bad, draft, 32, jpeg_quality=None)
