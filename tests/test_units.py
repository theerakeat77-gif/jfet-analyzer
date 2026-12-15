"""Task 1 (RED): parse/format units — ต้อง fail ก่อนมี src/units.py"""
import unittest

import _bootstrap  # noqa: F401  (adds src/ to sys.path)

from units import format_value, parse_quantity


class TestParse(unittest.TestCase):
    def test_current_units(self):
        self.assertAlmostEqual(parse_quantity("8mA", "current", "mA"), 8e-3)
        self.assertAlmostEqual(parse_quantity("8000uA", "current", "mA"), 8e-3)
        self.assertAlmostEqual(parse_quantity("0.008A", "current", "mA"), 8e-3)
        self.assertAlmostEqual(parse_quantity("8", "current", "mA"), 8e-3)

    def test_voltage_units(self):
        self.assertAlmostEqual(parse_quantity("-4V", "voltage", "V"), -4.0)
        self.assertAlmostEqual(parse_quantity("-4000mV", "voltage", "V"), -4.0)
        self.assertEqual(parse_quantity("0", "voltage", "V"), 0.0)

    def test_resistance_units(self):
        self.assertAlmostEqual(parse_quantity("2k", "resistance", "k"), 2e3)
        self.assertAlmostEqual(parse_quantity("2000ohm", "resistance", "k"), 2e3)
        self.assertAlmostEqual(parse_quantity("1M", "resistance", "k"), 1e6)
        self.assertAlmostEqual(parse_quantity("1.5", "resistance", "k"), 1.5e3)

    def test_invalid_values(self):
        for bad in ("abc", "", "8xyz", "mA", "-", "1e", "8,000uA"):
            with self.assertRaises(ValueError):
                parse_quantity(bad, "current", "mA")

    def test_unknown_kind(self):
        with self.assertRaises(ValueError):
            parse_quantity("8mA", "power", "mA")


class TestFormat(unittest.TestCase):
    def test_format(self):
        self.assertEqual(format_value(2e-3, "current"), "2.000 mA")
        self.assertEqual(format_value(15.0, "voltage"), "15.000 V")
        self.assertEqual(format_value(2e3, "resistance"), "2.000 kΩ")
        self.assertEqual(format_value(1e6, "resistance"), "1.000 MΩ")


if __name__ == "__main__":
    unittest.main()
