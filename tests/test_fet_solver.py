import math
import unittest

import _bootstrap  # noqa: F401

from fet_solver import analyze_case, case_defaults


class TestLab06Cases(unittest.TestCase):
    def test_ee02_jfet_self_bias_reference(self):
        r = analyze_case(**case_defaults("EE02"))
        self.assertAlmostEqual(r.idq, 2e-3, places=6)
        self.assertAlmostEqual(r.vgsq, -2.0, places=6)
        self.assertAlmostEqual(r.vdsq, 9.0, places=6)
        self.assertEqual(r.region, "SATURATION")
        self.assertTrue(r.model_valid)
        self.assertEqual(r.warnings, [])

    def test_ee03_jfet_voltage_divider_reference(self):
        r = analyze_case(**case_defaults("EE03"))
        self.assertAlmostEqual(r.vg, 3.0, places=6)
        self.assertAlmostEqual(r.vgsq, -1.1270, places=3)
        self.assertAlmostEqual(r.idq, 4.1270e-3, places=5)
        self.assertAlmostEqual(r.vdsq, 6.7460, places=3)
        self.assertEqual(r.region, "SATURATION")

    def test_ee04_dmos_fixed_positive_vgs(self):
        r = analyze_case(**case_defaults("EE04"))
        self.assertAlmostEqual(r.vgsq, 1.0, places=6)
        self.assertAlmostEqual(r.idq, 12.5e-3, places=6)
        self.assertAlmostEqual(r.vdsq, 8.75, places=6)
        self.assertEqual(r.region, "SATURATION")

    def test_ee06_dmos_voltage_divider(self):
        r = analyze_case(**case_defaults("EE06"))
        self.assertAlmostEqual(r.vg, 3.0, places=6)
        self.assertAlmostEqual(r.idq, 11.2660e-3, places=5)
        self.assertAlmostEqual(r.vgsq, 0.7468, places=3)
        self.assertEqual(r.region, "SATURATION")

    def test_ee07_emos_fixed_reference(self):
        r = analyze_case(**case_defaults("EE07"))
        self.assertAlmostEqual(r.idq, 4e-3, places=6)
        self.assertAlmostEqual(r.vgsq, 4.0, places=6)
        self.assertAlmostEqual(r.vdsq, 7.0, places=6)
        self.assertEqual(r.region, "SATURATION")

    def test_ee08_emos_divider_reference(self):
        r = analyze_case(**case_defaults("EE08"))
        self.assertAlmostEqual(r.vg, 5.0, places=6)
        self.assertAlmostEqual(r.idq, 2e-3, places=6)
        self.assertAlmostEqual(r.vgsq, 4.0, places=6)
        self.assertAlmostEqual(r.vdsq, 10.0, places=6)
        self.assertEqual(r.region, "SATURATION")

    def test_ee09_emos_feedback_reference(self):
        r = analyze_case(**case_defaults("EE09"))
        self.assertAlmostEqual(r.idq, 4e-3, places=6)
        self.assertAlmostEqual(r.vgsq, 4.0, places=6)
        self.assertAlmostEqual(r.vd, 4.0, places=6)
        self.assertAlmostEqual(r.vdsq, 4.0, places=6)
        self.assertEqual(r.region, "SATURATION")

    def test_all_ee_cases_solve(self):
        for cid in ["EE01","EE02","EE03","EE04","EE05","EE06","EE07","EE08","EE09"]:
            r = analyze_case(**case_defaults(cid))
            self.assertIn(r.region, {"SATURATION", "OHMIC", "CUTOFF"})
            self.assertTrue(math.isfinite(r.idq))
            self.assertLess(abs(r.res_device), 1e-6)

    def test_ee07_cutoff_when_vg_below_vt(self):
        p = case_defaults("EE07")
        p["vgg"] = 1.5
        r = analyze_case(**p)
        self.assertEqual(r.region, "CUTOFF")
        self.assertAlmostEqual(r.idq, 0.0, places=9)
        self.assertTrue(any("Cutoff" in w for w in r.warnings))

    def test_invalid_vp_rejected(self):
        p = case_defaults("EE02")
        p["vp"] = 4.0
        with self.assertRaises(ValueError):
            analyze_case(**p)
