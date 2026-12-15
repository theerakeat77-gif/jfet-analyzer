# Validation Record — JFET Analyzer (Lab 05)

วันที่ตรวจ: 2026-12-15
สภาพแวดล้อม: Windows 11, PowerShell, Python 3.15.2, matplotlib 3.11.2

คำสั่งที่ใช้ทั้งเอกสาร:

```powershell
python -m unittest discover -s tests          # ชุดทดสอบอัตโนมัติ
python src/cli.py --idss 8mA --vp -4V --vdd 15V --rd 2k --rs 1k
```

## 1. ผลชุดทดสอบอัตโนมัติ

```
Ran 67 tests in 2.606s
OK
```

67 เคส = 51 เคสของ CLI/model ครอบคลุม AC-01 … AC-13 ใน `docs/design.md`
(Transfer, Bias Solver, Region, Residual, Ohmic reference, การแปลงหน่วย,
การปฏิเสธอินพุต รวมถึง `RG` ติดลบผ่าน CLI, การสร้างไฟล์กราฟ) + 16 เคสของ web server/API
(`tests/test_web_server.py`: หน้าเว็บ, `POST /api/solve`, Validation error, defaults)

> หมายเหตุเรื่องทศนิยม: ตาราง CLI แสดง 3 ตำแหน่ง (เช่น `1.694 mA`, `3.912 µA`,
> `5.481 mA`) ส่วนตัวเลข 4 ตำแหน่งในเอกสารนี้เป็นค่าภายในจาก solver/ohmic reference
> ที่ใช้ตรวจสอบ

## 2. ค่าอ้างอิงที่คำนวณมือ (Independent hand calculation)

### 2.1 Transfer Characteristic — `IDSS = 8 mA`, `VP = −4 V`

| เคส | VGS | คำนวณมือ | ผลจากโปรแกรม | สถานะ |
|---|---|---|---|---|
| J1 | 0 V | `8(1 − 0/−4)² = 8.000 mA` | `8.000 mA` | PASS |
| J2 | −4 V (= VP) | Cutoff → `0 mA` | `0.000 mA` | PASS |
| J3 | −2 V | `8(1 − 0.5)² = 2.000 mA` | `2.000 mA` | PASS |
| — | −1 V | `8(1 − 0.25)² = 4.500 mA` | `4.500 mA` | PASS |

### 2.2 Self-Bias Q-point — `VDD = 15 V`, `RD = 2 kΩ`, `RS = 1 kΩ`

แก้มือ: `VGS = −ID·RS = −ID` (mA·kΩ = V) และ `ID = 8(1 − ID/4)²`

```
ID = 8(1 − ID/4)²
ID² − 10ID + 16 = 0            (คูณกระจายแล้วหารด้วย 0.5)
ID = 2 mA  หรือ  ID = 8 mA
ราก 8 mA → VGS = −8 V < VP = −4 V  →  อยู่นอกแบบจำลอง ใช้ไม่ได้
⇒ IDQ = 2.000 mA, VGSQ = −2.000 V
   VD = 15 − 2(2) = 11.000 V, VS = 2(1) = 2.000 V, VDS = 9.000 V
   VDS(sat,min) = VGS − VP = −2 + 4 = 2.000 V  →  9 ≥ 2  ⇒ SATURATION
```

| ค่า | คำนวณมือ | ผลจากโปรแกรม | สถานะ |
|---|---|---|---|
| IDQ | 2.000 mA | 2.000 mA | PASS |
| VGSQ | −2.000 V | −2.000 V | PASS |
| VD / VS | 11.000 V / 2.000 V | 11.000 V / 2.000 V | PASS |
| VDSQ | 9.000 V | 9.000 V | PASS |
| Region | SATURATION | SATURATION | PASS |
| Residual (Shockley / Bias) | 0 / 0 | `0.00e+00 A` / `0.00e+00 V` → PASS | PASS |

### 2.3 `VDD = 6 V` (เปลี่ยนค่าเดียวจาก 2.2)

| ค่า | คำนวณมือ | ผลจากโปรแกรม | สถานะ |
|---|---|---|---|
| IDQ | 2.000 mA (self-bias ไม่ขึ้นกับ VDD) | 2.000 mA | PASS |
| VDSQ | `6 − 2(3) = 0.000 V` | 0.000 V | PASS |
| VDS(sat,min) | 2.000 V | 2.000 V | PASS |
| Region | `0 < 2` ⇒ OHMIC — **ต้องมี WARNING** | OHMIC + WARNING | PASS |
| ค่าอ้างอิง Ohmic | แทนกลับสมการ Ohmic ได้ 1.6943 mA / 0.9172 V | 1.6943 mA / 0.9172 V | PASS |

> โปรแกรม **ไม่** รายงานว่า "สำเร็จ" เมื่อ Q-point หลุดย่าน — แสดง Warning
> `VDSQ (4.750 V) < VDS(sat,min) (6.000 V) ...` หรือกรณีนี้ `VDSQ (0.000 V) < ...`
> พร้อมค่าอ้างอิงย่าน Ohmic ที่ติดป้าย "นอกแบบจำลอง"

### 2.4 อินพุตผิดเงื่อนไข (J6)

| อินพุต | คำนวณมือ/คาดหวัง | ผลจากโปรแกรม | สถานะ |
|---|---|---|---|
| `--vp 4V` | Error เพราะ N-channel ต้อง `VP < 0` | `Error: VP ต้องน้อยกว่า 0 ...` + exit 2, ไม่มีตาราง IDQ | PASS |
| `--vgs 1V` | Error นอกขอบเขต (`VGS > 0`) | exit 2 พร้อมชื่อพารามิเตอร์ | PASS |
| `--vgg 1V` | Error (Gate ไบอัสบวก) | `Error: VGG ต้องไม่มากกว่า 0 ...` | PASS |
| `--idss abc` | Error อ่านค่าไม่ได้ | `Error: IDSS: ค่า 'abc' ไม่ถูกต้อง...` | PASS |
| `--rd -1k` | Error ค่าติดลบ | `Error: RD ต้องไม่ติดลบ ...` | PASS |
| `--rg -1k` | Error ค่าติดลบ (แม้ RG ไม่ใช้คำนวณ ก็ต้องผ่าน validation) | `Error: RG ต้องไม่ติดลบ (ได้รับ -1000.0 Ω)` + exit 2, ไม่มีตาราง IDQ | PASS |

## 3. การทดสอบที่ออกแบบมาเพื่อจับบั๊กเฉพาะทาง

### 3.1 หน่วยต่างกันต้องให้ผลเดียวกัน (AC-07)

```powershell
python src/cli.py --idss 8mA    --vp -4V     --vdd 15V   --rd 2k      --rs 1k
python src/cli.py --idss 8000uA --vp -4000mV --vdd 15000mV --rd 2000ohm --rs 1000ohm
```

ทั้งสองคำสั่งพิมพ์ `IDQ = 2.000 mA (2.000e-03 A)` เหมือนกัน → ไม่มีการผสมหน่วย

### 3.2 `RG` ต้องไม่เปลี่ยน Q-point (AC-08)

`--rg 1k` กับ `--rg 10M` ให้ `IDQ` บรรทัดเดียวกัน และผลลัพธ์พิมพ์หมายเหตุ
`(ไม่ถูกใช้คำนวณ เพราะ IG ≈ 0)` — ตรงกับสมมติฐาน `IG ≈ 0` ของแบบจำลอง

### 3.3 ใกล้ Cutoff (AC-10) — `RS = 1 MΩ`

| ค่า | คำนวณมือ | ผลจากโปรแกรม | สถานะ |
|---|---|---|---|
| IDQ | 3.9116 µA (≈ 0.05% ของ IDSS) | 3.912 µA (0.0039 mA) | PASS |
| VGSQ | `−ID·RS ≈ −3.9116 V` | −3.9116 V | PASS |
| VDSQ | `15 − ID(RD + RS) = 15 − 3.9116 µA × 1.002 MΩ = 11.081 V` | 11.0806 V | PASS |
| Warning | ต้องเตือน "ใกล้ Cutoff" | `IDQ (3.912 µA) < 1% ของ IDSS ...` | PASS |

### 3.4 โจทย์ตัวอย่างในชั้นเรียน — Gate Bias (AC-11)

วงจร: `VDD = 16 V`, `RD = 2 kΩ`, `RG = 1 MΩ`, แบตเตอรี่ 2 V ที่ Gate (ขั้ว − เข้า Gate),
Source ต่อกราวด์, `IDSS = 10 mA`, `VP = −8 V`
⇒ `VGG = −2 V`, ไม่มี `RS` ⇒ `VGS = −2 V` คงที่ (ไม่ใช่ Self-Bias)

```
Shockley : ID = 10(1 − (−2)/(−8))² = 5.625 mA
           VD = 16 − 5.625(2) = 4.750 V, VS = 0, VDS = 4.750 V
ตรวจย่าน : VDS(sat,min) = VGS − VP = −2 + 8 = 6.000 V
           4.750 < 6.000  ⇒  OHMIC  (Shockley ใช้ไม่ได้)
ย่าน Ohmic: ID = 5.4806 mA, VDS = 5.0388 V
           (แก้ ID = (IDSS/VP²)[2(VGS−VP)VDS − VDS²], VDS = VDD − ID·RD)
```

| ค่า | คำนวณมือ | ผลจากโปรแกรม | สถานะ |
|---|---|---|---|
| IDQ (Shockley) | 5.625 mA | 5.625 mA | PASS |
| VDSQ | 4.750 V | 4.750 V | PASS |
| Region | OHMIC + warning | OHMIC + WARNING | PASS |
| ค่าอ้างอิง Ohmic | 5.4806 mA / 5.0388 V | 5.4806 mA / 5.0388 V | PASS |

ภาพหลักฐาน: [`outputs/example_gate_bias.png`](../outputs/example_gate_bias.png)

### 3.5 `VGG = −9 V` (ต่ำกว่า `VP = −8 V`) — AC-12

| ค่า | คำนวณมือ | ผลจากโปรแกรม | สถานะ |
|---|---|---|---|
| IDQ | Cutoff → 0 | 0.000 mA | PASS |
| VGSQ | −9.000 V | −9.000 V | PASS |
| VDSQ | 16.000 V (ไม่มีกระแส) | 16.000 V | PASS |
| Region | CUTOFF + warning | CUTOFF + WARNING | PASS |

> เคสนี้คือเคสที่ทำให้ 발견บั๊กเชิงทฤษฎีก่อนเขียนโค้ด: ถ้า Bisection ใช้พหุนามดิบ
> `IDSS(1−VGS/VP)²` เมื่อ `VGS < VP` ค่าจะเพิ่มกลับขึ้น ทำให้ `f(IDSS) < 0` และ Solver
> ล้มเหลว (ได้ ID = IDSS = 8 mA ทั้งที่ควรเป็น 0) — แก้โดยให้ `transfer_current`
> เป็น piecewise (คืน 0 เมื่อ `VGS ≤ VP`) ตาม DD-01

## 4. ตรวจกราฟ

`outputs/transfer_curve.png` (คำสั่งใน §1):

- แกน X = `VGS (V)` ช่วง `VP … 0 V`, แกน Y = `ID (mA)`
- เส้น Transfer Curve คำนวณจากสมการเดียวกับตาราง (ไม่ใช่การวาดมือ)
- เส้น Bias `VGS = 0.00 − ID·RS` ตัดเส้นโค้งที่ `(−2.000 V, 2.000 mA)` ตรงกับ Q-point
- จุด Q และกล่องสรุปแสดง `VGSQ`, `IDQ`, `VDSQ`, Region
- เส้น `VP = −4.00 V` (pinch-off) แสดงขอบเขตที่สมการใช้ได้
- เส้น Bias ถูกตัดให้อยู่ในช่วง `VP … 0 V` (ไม่ลากออกนอกโดเมน) เพื่อให้กรณี `RS`
  ใหญ่มาก เช่น AC-10 (`RS = 1 MΩ`) ยังอ่านกราฟได้ตามปกติ
- ข้อความ `PASS` ของ residual เป็นการตรวจเชิงตัวเลขเท่านั้น ไม่ได้แปลว่าอยู่ใน Saturation —
  Operating Region และ Warning แสดงแยกต่างหาก

## 5. สรุป

| หมวด | ผล |
|---|---|
| AC-01 … AC-13 | ผ่านทุกข้อ (67 tests OK) |
| ค่าที่คำนวณมือ 4 เคสหลัก (J1, J3, J4, J5) | ตรงทุกหลัก |
| เคสที่ต้องเตือน (J5, AC-10, AC-11) | เตือนครบ ไม่รายงานเป็น "สำเร็จ" |
| เคสอินพุตผิด (J6) | exit 2 + ข้อความระบุพารามิเตอร์ ไม่พิมพ์ตาราง |

## 6. หน้าเว็บ (ส่วนเสริม — static page + stdlib server)

รัน: `python src/web_server.py` → เปิด `http://127.0.0.1:8000/`
หน้าเว็บเรียก `POST /api/solve` ซึ่งใช้ `units` / `jfet_model` / `self_bias` ชุดเดียวกับ CLI
(ไม่ใช้ Flask, ไม่เพิ่ม dependency) — ตรวจด้วยเบราว์เซอร์จริง (ในแอป) และ test 16 เคส

| การตรวจ | คาดหวัง | ผลจริง |
|---|---|---|
| เปิดหน้าเว็บ (ค่าเริ่มต้น AC-04) | แสดง `2.000 mA`, `SATURATION` อัตโนมัติ + กราฟมีเส้น Curve/Bias/Q | ผ่าน — Canvas มีพิกเซลสีน้ำเงิน/ส้ม/แดง, 41 จุด, ไม่มี console error |
| ปุ่มตัวอย่าง Gate Bias (AC-11) | `5.625 mA`, `4.750 V`, `OHMIC` + Warning + ค่าอ้างอิง Ohmic | ผ่าน — `5.481 mA / 5.039 V`, โหมด Gate Bias, 81 จุด |
| ปุ่มตัวอย่างใกล้ Cutoff (AC-10) | `3.912 µA`, Warning "ใกล้ Cutoff" | ผ่าน — IDQ `3.912 µA`, VDSQ `11.081 V`, Warning แสดง |
| กรอก `VP = 4V` แล้วกดคำนวณ | Error ระบุ `VP` และ **ไม่แสดงตารางผลลัพธ์** | ผ่าน — results body ถูกซ่อน, canvas ถูกล้าง, ข้อความ `Error ≠ Result` |
| กู้คืนด้วยปุ่ม AC-04 | กลับมาแสดงผลปกติ | ผ่าน — Error หาย, ผล `2.000 mA / SATURATION` |
| เลย์เอาต์ | ไม่มี horizontal overflow | ผ่าน — `scrollWidth ≤ innerWidth` |
