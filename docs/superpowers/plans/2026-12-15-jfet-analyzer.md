# แผนการพัฒนา JFET Analyzer (Lab 05)

> **สำหรับ agent ที่ลงมือทำ:** ใช้ sub-skill `superpowers:executing-plans` (inline)
> ติดตามความคืบหน้าใน ledger และทำตาม checkbox (`- [ ]`)

**เป้าหมาย:** โปรแกรม Python คำนวณ Transfer Curve ของ N-channel JFET และ DC Bias
Q-point (Self-Bias เป็นหลัก, รองรับ Gate Bias ผ่าน `VGG`) พร้อมตรวจ Operating Region,
Residual และ Warning ตาม `docs/design.md`

**สถาปัตยกรรม:** 4 โมดูลใน `src/` — `units.py` (แปลงหน่วย → SI), `jfet_model.py`
(Shockley + curve), `self_bias.py` (bisection + region + residual + ohmic ref),
`cli.py` (argparse + ตาราง + PNG)

**เทคโนโลยี:** Python 3.15 standard library (`argparse`, `dataclasses`, `unittest`) +
`matplotlib` 3.11

**Spec:** `docs/design.md` (6b24902)

## ข้อกำหนดร่วม (Global Constraints)

- **หน่วยภายใน SI เท่านั้น** (`A`, `Ω`, `V`) — แปลงที่ `units.py` ตอนรับเข้า และตอนแสดงผล
- `transfer_current` ต้องเป็น **piecewise**: `VGS ≤ VP → 0.0`, `VP < VGS ≤ 0 → IDSS(1−VGS/VP)²`,
  `VGS > 0 → ValueError` — ห้ามใช้พหุนามดิบใน Bisection (DD-01)
- **ห้าม clamp** — รายงานค่าดิบ + Warning (DD-02)
- Validation ล้มเหลว → ข้อความ Error ภาษาไทยระบุชื่อพารามิเตอร์, `exit code 2`,
  **ห้ามพิมพ์ตาราง Q-point** (NFR-04)
- `RG` รับเข้าแต่ไม่ใช้คำนวณ + พิมพ์หมายเหตุ `(ไม่ใช้คำนวณ เพราะ IG ≈ 0)` (DD-05)
- Residual tolerate ≤ 1e-9 (SI)
- Dependency: standard library + `matplotlib` เท่านั้น; test ด้วย `unittest`
- ไม่มี Web UI / AC analysis / SPICE / MOSFET

---

## Task 1 — `src/units.py` (แปลงหน่วย)

**ไฟล์:** `src/units.py`, `tests/_bootstrap.py`, `tests/test_units.py`, `requirements.txt`

**Interfaces:**
- `parse_quantity(text: str, kind: str, default_unit: str) -> float` — คืนค่า SI
- `format_value(value_si: float, kind: str) -> str` — ข้อความพร้อมหน่วย
- `KINDS = {"current", "voltage", "resistance"}`

**ขั้นที่ 1 — เขียน test ที่ยังไม่ผ่าน**

```python
# tests/test_units.py
import math, unittest, _bootstrap  # noqa
from units import parse_quantity, format_value

class TestParse(unittest.TestCase):
    def test_current_units(self):
        self.assertAlmostEqual(parse_quantity("8mA", "current", "mA"), 8e-3)
        self.assertAlmostEqual(parse_quantity("8000uA", "current", "mA"), 8e-3)
        self.assertAlmostEqual(parse_quantity("0.008A", "current", "mA"), 8e-3)
        self.assertAlmostEqual(parse_quantity("8", "current", "mA"), 8e-3)   # default
    def test_voltage_units(self):
        self.assertAlmostEqual(parse_quantity("-4V", "voltage", "V"), -4.0)
        self.assertAlmostEqual(parse_quantity("-4000mV", "voltage", "V"), -4.0)
        self.assertAlmostEqual(parse_quantity("0", "voltage", "V"), 0.0)
    def test_resistance_units(self):
        self.assertAlmostEqual(parse_quantity("2k", "resistance", "k"), 2e3)
        self.assertAlmostEqual(parse_quantity("2000ohm", "resistance", "k"), 2e3)
        self.assertAlmostEqual(parse_quantity("1M", "resistance", "k"), 1e6)
        self.assertAlmostEqual(parse_quantity("1.5", "resistance", "k"), 1.5e3)
    def test_invalid_values(self):
        for bad in ("abc", "", "8xyz", "mA"):
            with self.assertRaises(ValueError):
                parse_quantity(bad, "current", "mA")
    def test_thousand_separator_rejected(self):
        with self.assertRaises(ValueError):
            parse_quantity("8,000uA", "current", "mA")

class TestFormat(unittest.TestCase):
    def test_format(self):
        self.assertEqual(format_value(2e-3, "current"), "2.000 mA")
        self.assertEqual(format_value(15.0, "voltage"), "15.000 V")
        self.assertEqual(format_value(2e3, "resistance"), "2.000 kΩ")
        self.assertEqual(format_value(1e6, "resistance"), "1.000 MΩ")
```

**ขั้นที่ 2 — รันและดูว่า fail** `python -m unittest tests.test_units` → `ModuleNotFoundError` / FAILED
**ขั้นที่ 3 — implement** `units.py`
**ขั้นที่ 4 — รันซ้ำ** → `OK`

**Commit:** `feat(units): parse suffixed quantities into SI`

---

## Task 2 — `src/jfet_model.py` (Shockley + curve)

**Interfaces:**
- `validate_transfer_inputs(idss_a, vp_v, vgs_v) -> None`
- `transfer_current(idss_a, vp_v, vgs_v) -> float` (A)
- `transfer_curve(idss_a, vp_v, step=0.1) -> list[tuple[float, float]]`

**ขั้นที่ 1 — test**

```python
class TestTransferCurrent(unittest.TestCase):
    def test_vgs_zero_equals_idss(self):        # AC-01
        self.assertAlmostEqual(transfer_current(8e-3, -4.0, 0.0), 8e-3, places=9)
    def test_pinch_off_is_zero(self):           # AC-02
        self.assertEqual(transfer_current(8e-3, -4.0, -4.0), 0.0)
        self.assertEqual(transfer_current(8e-3, -4.0, -5.0), 0.0)
    def test_midpoint(self):                    # AC-03
        self.assertAlmostEqual(transfer_current(8e-3, -4.0, -2.0), 2e-3, places=9)
    def test_positive_vgs_rejected(self):       # AC-06
        with self.assertRaises(ValueError): transfer_current(8e-3, -4.0, 1.0)
    def test_positive_vp_rejected(self):
        with self.assertRaises(ValueError): transfer_current(8e-3, 4.0, -2.0)
    def test_nonpositive_idss_rejected(self):
        with self.assertRaises(ValueError): transfer_current(0.0, -4.0, -2.0)

class TestTransferCurve(unittest.TestCase):
    def test_endpoints_and_step(self):
        pts = transfer_curve(8e-3, -4.0, step=0.1)
        self.assertEqual(len(pts), 41)
        self.assertAlmostEqual(pts[0][0], -4.0)      # VP
        self.assertAlmostEqual(pts[-1][0], 0.0)      # 0 V
        self.assertEqual(pts[0][1], 0.0)             # cutoff ที่ VP
        self.assertAlmostEqual(pts[-1][1], 8e-3)
    def test_step_divisibility(self):
        pts = transfer_curve(8e-3, -3.0, step=0.1)
        self.assertEqual(len(pts), 31)
        self.assertAlmostEqual(pts[-1][0], 0.0)
```

**Expected:** AC-01 `8.000 mA`, AC-02 `0`, AC-03 `2.000 mA`, curve 41 จุด

**Commit:** `feat(model): add piecewise Shockley transfer model and 0.1 V curve`

---

## Task 3 — `src/self_bias.py` (Q-point + region + residual + ohmic ref)

**Interfaces:**
- `validate_bias_inputs(vdd, rd, rs, rg, vgg, idss, vp) -> None`
- `solve_bias(vdd, rd, rs, vgg, idss, vp) -> QPoint`
- `classify_region(vgsq, vdsq, vp, idq, idss) -> (region, warnings)`
- `residuals(qpoint, idss, vp, rs, vgg) -> (res_shockley_a, res_bias_v)`
- `ohmic_reference(vdd, rd, rs, vgg, idss, vp) -> (id_a, vds_v) | None`
- `QPoint`: `idq, vgsq, vdsq, vd, vs, vg, region, warnings, res_shockley, res_bias, id_ohmic, vds_ohmic`

**ขั้นที่ 1 — test (ใช้ค่าจาก AC ใน design)**

```python
def solve(**kw):
    base = dict(vdd=15.0, rd=2e3, rs=1e3, vgg=0.0, idss=8e-3, vp=-4.0)
    base.update(kw); return solve_bias(**base)

AC-04: idq 2e-3, vgsq -2, vdsq 9, vd 11, vs 2, vg 0, region SATURATION, warnings == []
AC-05: vdd=6  -> vdsq 0, region OHMIC, warnings != [], id_ohmic is None
AC-11: vdd=16, rd=2e3, rs=0, vgg=-2, idss=10e-3, vp=-8
       -> idq 5.625e-3, vgsq -2, vdsq 4.75, region OHMIC,
          id_ohmic ≈ 5.4806e-3 (±1e-5), vds_ohmic ≈ 5.0388 (±1e-3)
AC-12: vgg=-9, idss=10e-3, vp=-8 -> idq 0, region CUTOFF
AC-10: rs=1e6 -> idq ≈ 3.9115e-6 (±1e-9), warning "ใกล้ Cutoff"
AC-09: |res_shockley| <= 1e-9 and |res_bias| <= 1e-9
AC-08: rs=1e3, rg irrelevant (rg 1e3 vs 10e6 -> same qpoint)
reject: vdd<=0, rd<0, rs<0, rg<0, vgg>0, vp>=0, idss<=0 -> ValueError
```

**ขั้นที่ 2 — รัน fail → ขั้นที่ 3 implement → ขั้นที่ 4 ผ่าน**

**หมายเหตุ Bisection:** `f(0) = 0` (เมื่อ `VGG ≤ VP`) → คืน `IDQ = 0` ทันที

**Commit:** `feat(bias): solve DC bias Q-point with region, residual and ohmic reference`

---

## Task 4 — `src/cli.py` (ตาราง + กราฟ)

**Interfaces:**
- `main(argv=None) -> int` (0 = สำเร็จ, 2 = validation error)
- options: `--idss --vp --vdd --rd --rs --rg --vgg --vgs --step --output --no-plot`

**ขั้นที่ 1 — test**

```python
class TestCli(unittest.TestCase):
    def test_ac04_exit_zero_and_output(self):
        rc = main(["--idss","8mA","--vp","-4V","--vdd","15V","--rd","2k","--rs","1k",
                   "--no-plot"], stdout=io.StringIO())
        self.assertEqual(rc, 0); text = captured...
        self.assertIn("2.000 mA", text); self.assertIn("SATURATION", text)
    def test_invalid_input_exit_2_no_table(self):
        rc = main(["--vp","4V","--no-plot"], stdout=...)
        self.assertEqual(rc, 2)
        self.assertNotIn("IDQ", text)   # ห้ามพิมพ์ตาราง
    def test_contrast_units_same_result(self):   # AC-07
        a = run(["--idss","8mA","--rd","2k","--rs","1k"])   # → IDQ 2.000 mA
        b = run(["--idss","8000uA","--rd","2000ohm","--rs","1000ohm"])
        self.assertEqual(a.qpoint_idq, b.qpoint_idq)
    def test_plot_created(self):
        main([... , "--output", tmp/...]) -> file exists and size > 0
```

**ขั้นที่ 4 — รันจริง** สร้าง `outputs/transfer_curve.png`

**Commit:** `feat(cli): print result table and save transfer curve PNG`

---

## Task 5 — Validation + README (Step 7–8)

- รันเคส J1…J6/AC ทั้งหมดจริง แล้วบันทึก Expected vs Observed ลง `docs/validation.md`
- เปิดภาพ `outputs/transfer_curve.png` ตรวจว่ามีแกน/หน่วย/จุด Q/เส้น bias
- เขียน `README.md`: วิธีรัน, ตัวอย่างผล, dependency, ขอบเขต, AI-assisted disclosure
- `git push`

**Commit:** `docs: record validation evidence and README for Lab 05`

---

## Review Focus
- Bisection ล้มเหลว/วนไม่จบเมื่อ `RS` ใหญ่, `VGG = 0`, `RS = 0`
- หน่วย: ทุกจุดที่รับ/แสดง ต้องไม่ผสม mA กับ A
- Warning ต้องไม่ถูกกลบด้วย "PASS" (Error ≠ Result)
- กราฟต้องอ่านได้: แกนมีหน่วย, Q-point ตรงกับตัวเลขในตาราง
