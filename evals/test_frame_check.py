"""Check a shared placement error against a separate order for frame 8."""

import unittest
from itertools import product

from frame_check import BOX, COLORS, STAMP, W, approved, candidate, frame, review_frame, source
from price_region_audit import Frame, audit


def matching_pair(center):
    """Let the output and its approval sheet make the same mistake."""
    pixels = source()
    if center is not None:
        cx, cy = center
        for y, row in enumerate(STAMP, cy - 3):
            for x, value in enumerate(row, cx - 3):
                if value != ".":
                    pixels[y * W + x] = COLORS[value]
    patch = "".join(pixels[y * W + x] for y in range(2, 14) for x in range(27, 38))
    return frame(pixels), Frame(11, 12, bytes.fromhex(patch))


class WorkOrderTests(unittest.TestCase):
    def test_same_error_in_both_inputs(self):
        original = frame(source())
        for center in [None, *product(range(30, 35), range(5, 11))]:
            with self.subTest(center=center):
                output, patch = matching_pair(center)
                self.assertTrue(audit(original, output, BOX, patch).accepted)
                check = review_frame(original, output, patch, (33, 7))
                self.assertEqual(check.accepted, center == (33, 7))
                self.assertEqual(check.order_mismatches == 0, center == (33, 7))
                self.assertTrue(review_frame(original, output, patch, center).accepted)
                self.assertEqual(review_frame(original, output, patch, None).accepted,
                                 center is None)

    def test_order_alone_does_not_authorize_output_damage(self):
        for case, center in [(2, None), (7, (33, 7)), (9, (33, 7))]:
            check = review_frame(frame(source()), frame(candidate(source(), case)),
                                 approved(case), center)
            self.assertEqual(check.order_mismatches, 0)
            self.assertFalse(check.accepted)

    def test_reject_clipped_or_ambiguous_instructions(self):
        output, patch = matching_pair((33, 7))
        for center in [(29, 7), (35, 7), (33, 4), (33, 11), (33.0, 7), (), "33,7"]:
            with self.assertRaises(ValueError):
                review_frame(frame(source()), output, patch, center)
