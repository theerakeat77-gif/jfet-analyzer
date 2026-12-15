"""Task 3 (RED): DC bias Q-point, region, residual, ohmic reference"""
import math
import unittest

import _bootstrap  # noqa: F401

from self_bias import (
    QPoint,
    classify_region,
    ohmic_reference,
    residuals,
    solve_bias,
    validate_bias_inputs,
)

BASE = dict(vdd=15.0, rd=2e3, rs=1e3, vgg=0.0, idss=8e-3, vp=-4.0)


def solve(**overrides):
    params = dict(BASE)
    params.update(overrides)
    return solve_bias(**params)


class TestAC04(unittest.TestCase):
    def setUp(self):
        self.q = solve()

    def test_values(self):
        self.assertAlmostEqual(self.q.idq, 2e-3, places=12)
        self.assertAlmostEqual(self.q.vgsq, -2.0, places=9)
        self.assertAlmostEqual(self.q.vdsq, 9.0, places=9)
        self.assertAlmostEqual(self.q.vd, 11.0, places=9)
        self.assertAlmostEqual(self.q.vs, 2.0, places=9)
        self.assertEqual(self.q.vg, 0.0)

    def test_saturation_without_warning(self):
        self.assertEqual(self.q.region, "SATURATION")
        self.assertEqual(self.q.warnings, [])

    def test_residuals_small(self):  # AC-09
        self.assertLessEqual(abs(self.q.res_shockley), 1e-9)
        self.assertLessEqual(abs(self.q.res_bias), 1e-9)

    def test_no_ohmic_reference_needed(self):
        self.assertIsNone(self.q.id_ohmic)


class TestAC05(unittest.TestCase):
    def test_vdd_too_low(self):
        q = solve(vdd=6.0)
        self.assertAlmostEqual(q.idq, 2e-3, places=12)
        self.assertAlmostEqual(q.vdsq, 0.0, places=9)
        self.assertEqual(q.region, "OHMIC")
        self.assertTrue(q.warnings)

    def test_ohmic_reference_exists_and_is_self_consistent(self):
        # VGS ขึ้นกับ ID เมื่อ RS > 0 สมการ Ohmic จึงมีรากที่ใช้ได้จริง
        q = solve(vdd=6.0)
        self.assertIsNotNone(q.id_ohmic)
        self.assertAlmostEqual(q.id_ohmic, 1.6943e-3, places=6)
        self.assertAlmostEqual(q.vds_ohmic, 0.9172, places=3)
        self.assertLessEqual(q.vds_ohmic, q.vgsq - (-4.0) + 1e-9)


class TestAC11(unittest.TestCase):
    """โจทย์ตัวอย่างในชั้นเรียน: gate bias, ไม่มี RS"""

    def setUp(self):
        self.q = solve(vdd=16.0, rd=2e3, rs=0.0, vgg=-2.0, idss=10e-3, vp=-8.0)

    def test_shockley_values(self):
        self.assertAlmostEqual(self.q.idq, 5.625e-3, places=12)
        self.assertAlmostEqual(self.q.vgsq, -2.0, places=9)
        self.assertAlmostEqual(self.q.vdsq, 4.75, places=9)
        self.assertAlmostEqual(self.q.vd, 4.75, places=9)
        self.assertAlmostEqual(self.q.vs, 0.0, places=9)

    def test_region_is_ohmic_with_warning(self):
        self.assertEqual(self.q.region, "OHMIC")
        self.assertTrue(any("Ohmic" in w or "Saturation" in w for w in self.q.warnings))

    def test_ohmic_reference(self):
        self.assertIsNotNone(self.q.id_ohmic)
        self.assertAlmostEqual(self.q.id_ohmic, 5.4806e-3, places=6)
        self.assertAlmostEqual(self.q.vds_ohmic, 5.0388, places=3)


class TestAC12(unittest.TestCase):
    def test_vgg_below_pinch_off_is_cutoff(self):
        q = solve(vdd=16.0, rd=2e3, rs=0.0, vgg=-9.0, idss=10e-3, vp=-8.0)
        self.assertEqual(q.idq, 0.0)
        self.assertEqual(q.region, "CUTOFF")
        self.assertAlmostEqual(q.vdsq, 16.0, places=9)
        self.assertTrue(q.warnings)


class TestAC10(unittest.TestCase):
    def test_near_cutoff_warns(self):
        q = solve(rs=1e6)
        self.assertAlmostEqual(q.idq, 3.9116e-6, places=9)
        self.assertLess(q.idq, 0.01 * 8e-3)
        self.assertTrue(any("Cutoff" in w for w in q.warnings))


class TestUnitlessInvariance(unittest.TestCase):
    def test_vgg_zero_matches_ac04(self):  # AC-13 (VGG default)
        self.assertAlmostEqual(solve(vgg=0.0).idq, solve().idq, places=15)

    def test_rs_zero_vgg_zero_gives_idss(self):
        q = solve(rs=0.0, vdd=30.0)
        self.assertAlmostEqual(q.idq, 8e-3, places=12)


class TestValidation(unittest.TestCase):
    def test_valid(self):
        self.assertIsNone(
            validate_bias_inputs(15.0, 2e3, 1e3, 1e6, 0.0, 8e-3, -4.0)
        )

    def test_rejects_bad_values(self):
        bad = [
            dict(vdd=0.0),
            dict(vdd=-1.0),
            dict(rd=-1.0),
            dict(rs=-1.0),
            dict(vgg=0.5),
            dict(idss=0.0),
            dict(vp=0.0),
            dict(vp=4.0),
            dict(vdd=math.inf),
        ]
        for case in bad:
            params = dict(BASE)
            params.update(case)
            with self.assertRaises(ValueError, msg=str(case)):
                validate_bias_inputs(
                    params["vdd"],
                    params["rd"],
                    params["rs"],
                    1e6,
                    params["vgg"],
                    params["idss"],
                    params["vp"],
                )

    def test_rejects_negative_rg(self):
        with self.assertRaises(ValueError):
            validate_bias_inputs(15.0, 2e3, 1e3, -1.0, 0.0, 8e-3, -4.0)


class TestHelpers(unittest.TestCase):
    def test_classify_saturation(self):
        region, warnings = classify_region(-2.0, 9.0, -4.0, 2e-3, 8e-3)
        self.assertEqual((region, warnings), ("SATURATION", []))

    def test_classify_cutoff(self):
        region, warnings = classify_region(-4.5, 15.0, -4.0, 0.0, 8e-3)
        self.assertEqual(region, "CUTOFF")
        self.assertTrue(warnings)

    def test_residuals_zero_for_consistent_point(self):
        q = solve()
        res_shockley, res_bias = residuals(q, 8e-3, -4.0, 1e3, 0.0)
        self.assertLess(abs(res_shockley), 1e-12)
        self.assertLess(abs(res_bias), 1e-12)

    def test_ohmic_reference_none_without_load_resistors(self):
        # ไม่มี RD/RS -> VDS = VDD ค้างอยู่ใน Saturation ไม่มีคำตอบ Ohmic ที่ใช้ได้
        self.assertIsNone(ohmic_reference(15.0, 0.0, 0.0, 0.0, 8e-3, -4.0))


if __name__ == "__main__":
    unittest.main()
