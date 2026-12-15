"""Task 4 (RED): CLI table + PNG output"""
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import _bootstrap  # noqa: F401

from cli import main

BASE = ["--idss", "8mA", "--vp", "-4V", "--vdd", "15V", "--rd", "2k", "--rs", "1k"]


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def idq_line(text: str) -> str:
    for line in text.splitlines():
        if "IDQ" in line:
            return line.strip()
    return ""


class TestSuccess(unittest.TestCase):
    def test_ac04_table(self):
        code, out, _ = run(BASE + ["--no-plot"])
        self.assertEqual(code, 0)
        self.assertIn("2.000 mA", out)
        self.assertIn("SATURATION", out)
        self.assertIn("PASS", out)
        self.assertIn("VDS(sat,min)", out)

    def test_rg_is_documented_but_unused(self):  # AC-08
        _, low, _ = run(BASE + ["--rg", "1k", "--no-plot"])
        _, high, _ = run(BASE + ["--rg", "10M", "--no-plot"])
        self.assertEqual(idq_line(low), idq_line(high))
        self.assertIn("ไม่ถูกใช้คำนวณ", high)

    def test_unit_variants_give_same_qpoint(self):  # AC-07
        _, metric, _ = run(BASE + ["--no-plot"])
        _, scaled, _ = run(
            [
                "--idss", "8000uA", "--vp", "-4000mV", "--vdd", "15000mV",
                "--rd", "2000ohm", "--rs", "1000ohm", "--no-plot",
            ]
        )
        self.assertEqual(idq_line(metric), idq_line(scaled))

    def test_transfer_point_query(self):
        code, out, _ = run(BASE + ["--vgs", "-2V", "--no-plot"])
        self.assertEqual(code, 0)
        self.assertIn("2.000 mA", out)
        self.assertIn("Transfer", out)

    def test_gate_bias_example(self):
        code, out, _ = run(
            ["--vdd", "16V", "--rd", "2k", "--rs", "0", "--rg", "1M",
             "--vgg", "-2V", "--idss", "10mA", "--vp", "-8V", "--no-plot"]
        )
        self.assertEqual(code, 0)
        self.assertIn("5.625 mA", out)
        self.assertIn("OHMIC", out)
        self.assertIn("5.481", out)  # ohmic reference
        self.assertIn("WARNING", out)


class TestFailures(unittest.TestCase):
    def test_positive_vp_exit_2_without_table(self):
        code, out, err = run(["--vp", "4V", "--no-plot"])
        self.assertEqual(code, 2)
        self.assertNotIn("IDQ", out)
        self.assertIn("VP", err)

    def test_positive_vgg_rejected(self):
        code, out, err = run(BASE + ["--vgg", "1V", "--no-plot"])
        self.assertEqual(code, 2)
        self.assertIn("VGG", err)

    def test_garbage_number_rejected(self):
        code, _, err = run(BASE + ["--idss", "abc", "--no-plot"])
        self.assertEqual(code, 2)
        self.assertIn("IDSS", err)

    def test_negative_resistor_rejected(self):
        code, _, err = run(BASE + ["--rd", "-1k", "--no-plot"])
        self.assertEqual(code, 2)
        self.assertIn("RD", err)

    def test_negative_rg_rejected(self):  # FR-09 / design §4.1
        code, out, err = run(BASE + ["--rg", "-1k", "--no-plot"])
        self.assertEqual(code, 2)
        self.assertNotIn("IDQ", out)
        self.assertIn("RG", err)


class TestPlot(unittest.TestCase):
    def test_plot_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "graph.png"
            code, out, _ = run(BASE + ["--output", str(target)])
            self.assertEqual(code, 0)
            self.assertTrue(target.exists())
            self.assertGreater(os.path.getsize(target), 5000)
            self.assertIn(str(target), out)

    def test_no_plot_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "graph.png"
            code, _, _ = run(BASE + ["--output", str(target), "--no-plot"])
            self.assertEqual(code, 0)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
