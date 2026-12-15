"""Task 2 (RED): Shockley transfer model + curve samples"""
import unittest

import _bootstrap  # noqa: F401

from jfet_model import (
    transfer_curve,
    transfer_current,
    validate_transfer_inputs,
)

IDSS = 8e-3
VP = -4.0


class TestTransferCurrent(unittest.TestCase):
    def test_vgs_zero_equals_idss(self):  # AC-01
        self.assertAlmostEqual(transfer_current(IDSS, VP, 0.0), IDSS, places=12)

    def test_pinch_off_is_zero(self):  # AC-02
        self.assertEqual(transfer_current(IDSS, VP, VP), 0.0)
        self.assertEqual(transfer_current(IDSS, VP, -5.0), 0.0)

    def test_midpoint(self):  # AC-03
        self.assertAlmostEqual(transfer_current(IDSS, VP, -2.0), 2e-3, places=12)

    def test_quarter_point(self):
        self.assertAlmostEqual(transfer_current(IDSS, VP, -1.0), 4.5e-3, places=12)

    def test_positive_vgs_rejected(self):  # AC-06
        with self.assertRaises(ValueError):
            transfer_current(IDSS, VP, 1.0)

    def test_positive_vp_rejected(self):
        with self.assertRaises(ValueError):
            transfer_current(IDSS, 4.0, -2.0)

    def test_zero_idss_rejected(self):
        with self.assertRaises(ValueError):
            transfer_current(0.0, VP, -2.0)


class TestTransferCurve(unittest.TestCase):
    def test_vp_minus_4_has_41_points(self):
        points = transfer_curve(IDSS, VP, step=0.1)
        self.assertEqual(len(points), 41)
        self.assertAlmostEqual(points[0][0], VP, places=12)
        self.assertEqual(points[0][1], 0.0)
        self.assertAlmostEqual(points[-1][0], 0.0, places=12)
        self.assertAlmostEqual(points[-1][1], IDSS, places=12)

    def test_vp_minus_3_ends_exactly_at_zero(self):
        points = transfer_curve(IDSS, -3.0, step=0.1)
        self.assertEqual(len(points), 31)
        self.assertAlmostEqual(points[-1][0], 0.0, places=12)

    def test_monotonic_increasing(self):
        points = transfer_curve(IDSS, VP, step=0.1)
        currents = [i for _, i in points]
        self.assertEqual(currents, sorted(currents))

    def test_bad_step_rejected(self):
        with self.assertRaises(ValueError):
            transfer_curve(IDSS, VP, step=0.0)


class TestValidate(unittest.TestCase):
    def test_accepts_valid(self):
        self.assertIsNone(validate_transfer_inputs(IDSS, VP, -2.0))

    def test_rejects_positive_vgs(self):
        with self.assertRaises(ValueError) as ctx:
            validate_transfer_inputs(IDSS, VP, 0.5)
        self.assertIn("VGS", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
