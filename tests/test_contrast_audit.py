"""Regression cases for the unit of comparison: one shared control and six changes."""

import pytest

from evals.product_integrity.contrast import LINES, PROFILES, STEPS, summary


def observations():
    rows = []
    for profile in PROFILES:
        for i in range(4):
            control = dict(
                profile=profile,
                product=i,
                original="review" if i == 0 else "pass",
                matched="pass",
                with_draft="pass",
            )
            rows.append(dict(**control, step=0))
            for line in LINES:
                for step in STEPS:
                    erased = step == 1 and profile != "png"
                    rows.append(
                        {
                            **control,
                            "line": line,
                            "step": step,
                            "same_crop": erased,
                            "same_file": erased,
                            "matched": "pass" if erased else "review",
                            "with_draft": "review",
                        }
                    )
    return rows


def test_rejecting_both_is_not_a_success():
    rows = observations()
    scores = summary(rows)
    assert summary(list(reversed(rows))) == scores
    result = scores["jpeg45"]
    assert result["original"] == dict(
        false_holds=1, misses=18, missed_despite_difference=12, separated=0
    )
    assert result["matched"]["separated"] == 16
    assert result["same_file"] == 8
    assert result["with_draft"]["separated"] == 24
    assert scores["png"]["same_file"] == 0


def test_missing_repeated_and_invalid_outcomes_do_not_score():
    rows = observations()
    for bad in [rows[:-1], rows + [rows[0]], rows[:-1] + [rows[1]], rows[1:] + [rows[2]]]:
        with pytest.raises(ValueError):
            summary(bad)
    rows[0]["matched"] = "ignored"
    with pytest.raises(ValueError):
        summary(rows)
