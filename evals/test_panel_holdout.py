"""Run with python -m unittest evals.test_panel_holdout."""

from collections import Counter
from itertools import product
import unittest

import numpy as np

from evals import panel_holdout as panel


class PanelAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(panel.observations())
        cls.evaluation = [r for r in cls.rows if r["split"] == "evaluation"]

    def test_complete_disjoint_splits(self):
        self.assertTrue(set(panel.DEVELOPMENT).isdisjoint(panel.EVALUATION))
        for phase, items, cases in [
            ("development", panel.DEVELOPMENT, panel.LABELS),
            ("evaluation", panel.EVALUATION, {**panel.LABELS, **panel.EXTRA}),
        ]:
            rows = [r for r in self.rows if r["split"] == phase]
            self.assertEqual(
                Counter((x["product"], x["variant"]) for x in rows), Counter(product(items, cases))
            )
            self.assertTrue(all(x["expected"] == cases[x["variant"]] for x in rows))
        self.assertEqual((len(self.rows), len(self.evaluation)), (100, 72))

    def test_misses_and_false_holds_have_distinct_denominators(self):
        summary = panel.summarize(self.evaluation)
        for name, misses in [("top55", 48), ("review", 24), ("candidate", 8)]:
            self.assertEqual(
                summary[name], dict(clean=24, defects=48, false_holds=8, misses=misses)
            )
        self.assertEqual(summary["candidate_errors"], {"drifted_layout": 8, "micro_nick": 8})

    def test_top_region_is_blind_to_lower_damage(self):
        for row in self.evaluation:
            if row["variant"] == "lower_damage":
                self.assertEqual((row["top55"], row["candidate"]), ("allow", "hold"))
                self.assertIn("outside_component", row["signals"])

    def test_record_unresolved_cases(self):
        for row in self.evaluation:
            if row["variant"] == "micro_nick":
                self.assertEqual(row["area"], 16)
                self.assertEqual(row["candidate"], "allow")
            if row["variant"] == "drifted_layout":
                self.assertEqual(row["candidate"], "hold")
                self.assertIn("price_pattern", row["signals"])

    def test_unaligned_and_wrong_dtype(self):
        good = panel.render("jar-01", "before")
        with self.assertRaises(ValueError):
            panel.inspect(good, good[:-1], panel.CANDIDATE)
        with self.assertRaises(ValueError):
            panel.inspect(good, good.astype(np.float32), panel.CANDIDATE)

    def test_unknown_condition_rejected(self):
        with self.assertRaises(ValueError):
            panel.render("cup-01", "typo")
        with self.assertRaises(ValueError):
            panel.render("cup-00", "before")


if __name__ == "__main__":
    unittest.main()
