# JFET Analyzer — Transfer & Self-Bias

**ENG29 2121 · Lab 05 · Individual JFET Project**

โปรแกรม Python (CLI) สำหรับคำนวณ **Transfer Characteristic** ของ N-channel JFET
ตามสมการ Shockley และหา **DC Q-point** ของวงจร Self-Bias (รองรับ Gate Bias ผ่าน `VGG`)
พร้อมตรวจย่านการทำงาน (Saturation / Ohmic / Cutoff), ตรวจความแม่นยำด้วย residual
และวาดกราฟที่มีหน่วยครบ

![Transfer curve](outputs/transfer_curve.png)

## ลิงก์ส่งงาน

- Repository: <https://github.com/theerakeat77-gif/jfet-analyzer>
- **Commit SHA ของโค้ด Lab 05:** `31dad81` (`feat(web): add static web page with stdlib JSON API reusing JFET solver`) — commit สุดท้ายที่แก้โค้ด/หน้าเว็บ/กราฟ
- เอกสาร: [`docs/ideas.md`](docs/ideas.md) · [`docs/design.md`](docs/design.md) · [`docs/validation.md`](docs/validation.md)

> SHA ล่าสุดของ repo ดูได้ที่หน้า GitHub → **Commits** (commit ของเอกสารจะต่อท้ายโค้ดอีก 1 ตัว)

## สิ่งที่โปรแกรมทำ

| ความสามารถ | รายละเอียด |
|---|---|
| Transfer Curve | `ID = IDSS(1 − VGS/VP)²` ช่วง `VP ≤ VGS ≤ 0` ทุก 0.1 V (ตัดที่ Cutoff เมื่อ `VGS ≤ VP`) |
| Q-point | แก้ `VGS = VGG − ID·RS` ด้วย Bisection บน `[0, IDSS]` แล้วเลือก **รากที่อยู่ในย่าน** เท่านั้น |
| Region Check | `VDS ≥ VGS − VP` → SATURATION · ไม่ผ่าน → OHMIC + WARNING · `IDQ ≈ 0` → CUTOFF |
| Residual | แทน `IDQ, VGSQ` กลับในสมการ Shockley และสมการไบอัส (เกณฑ์ ≤ 1e-9) |
| Ohmic reference | เมื่อหลุด Saturation โปรแกรมคำนวณคำตอบย่าน Ohmic มาเทียบให้ (ติดป้าย "นอกแบบจำลอง") |
| Plot | `outputs/transfer_curve.png` — Transfer Curve + Bias Line + จุด Q + แกนมีหน่วย |
| หน้าเว็บ (ส่วนเสริม) | `web/index.html` + `src/web_server.py` — ฟอร์มกรอกค่า, ตาราง Q-point, Region badge, Warning, Residual, กราฟ Canvas (ใช้โมดูลคำนวณชุดเดียวกับ CLI) |

**ไม่ทำ:** MOSFET, P-channel, AC/small-signal, SPICE, Temperature sweep, Monte Carlo, เว็บ/GUI
(เหตุผลอยู่ใน [`docs/design.md` §8](docs/design.md))

## วิธีรัน

ต้องมี Python 3.10+ และ `matplotlib`

```powershell
python -m pip install -r requirements.txt

# Self-Bias (โหมดหลักของใบงาน)
python src/cli.py --idss 8mA --vp -4V --vdd 15V --rd 2k --rs 1k

# ถาม ID ที่ VGS หนึ่งค่า (โหมด Transfer)
python src/cli.py --vgs -2V --no-plot

# โจทย์ตัวอย่าง Gate Bias (ไม่มี RS, มีแบตเตอรี่ 2 V ที่ Gate)
# ระบุ --output เพื่อไม่ให้เขียนทับ outputs/transfer_curve.png ของงานหลัก
python src/cli.py --vdd 16V --rd 2k --rs 0 --rg 1M --vgg -2V --idss 10mA --vp -8V --output outputs/example_gate_bias.png
```

### หน้าเว็บ (ส่วนเสริม)

หน้าเว็บ interactive เรียกใช้โมดูลคำนวณชุดเดียวกับ CLI (`units`, `jfet_model`, `self_bias`)
ผ่านเซิร์ฟเวอร์ Python standard library — **ไม่ใช้ Flask และไม่เพิ่ม dependency**

```powershell
python src/web_server.py            # เปิด http://127.0.0.1:8000/
python src/web_server.py --port 8080 --open   # ระบุ port + เปิดเบราว์เซอร์อัตโนมัติ
```

เปิดเบราว์เซอร์ที่ <http://127.0.0.1:8000/> แล้วกรอก `IDSS`, `VP`, `VDD`, `RD`, `RS`, `RG`, `VGG`
กด **คำนวณ Q-point** จะได้ตาราง Q-point, Region badge, Warnings, Residual, ค่าอ้างอิง Ohmic
และกราฟ Transfer Curve + Bias Line + Q-point (มีปุ่มตัวอย่าง AC-04, AC-11, AC-10 ให้กด)
หากอินพุตผิด Validation หน้าเว็บจะแสดง Error และ **ไม่แสดงตารางผลลัพธ์** (Error ≠ Result)

### ตัวอย่างผลลัพธ์ (Self-Bias)

```
Q-point
  IDQ  = 2.000 mA  (2.000e-03 A)
  VGSQ = -2.000 V  (-2000.000 mV)
  VDSQ = 9.000 V
  VD   = 11.000 V
  VS   = 2.000 V
  VDS(sat,min) = VGSQ - VP = 2.000 V
  Region: SATURATION

Verification (แทนค่ากลับในสมการ — ตรวจเชิงตัวเลขเท่านั้น ไม่ได้ยืนยันย่านการทำงาน)
  Shockley residual: 0.000e+00 A → PASS
  Bias residual    : 0.000e+00 V → PASS

Warnings
  (ไม่มี)
```

### ตัวอย่างผลลัพธ์ (Gate Bias ที่หลุดย่าน)

```
Q-point
  IDQ  = 5.625 mA
  VGSQ = -2.000 V
  VDSQ = 4.750 V
  Region: OHMIC

Warnings
  WARNING: VDSQ (4.750 V) < VDS(sat,min) (6.000 V): ไม่อยู่ใน Saturation (Ohmic/Triode) — แบบจำลอง Shockley ใช้ไม่ได้

ค่าอ้างอิงย่าน Ohmic (นอกแบบจำลอง — เพื่อเทียบเท่านั้น)
  ID  = 5.481 mA
  VDS = 5.039 V
```

## พารามิเตอร์

ค่าไม่ใส่หน่วย = ใช้หน่วยเริ่มต้น (`IDSS` = mA, `R` = kΩ, `V` = V)
โปรแกรมแปลงทุกค่าเป็น **SI (A, Ω, V)** ก่อนคำนวณ แล้วแปลงกลับตอนแสดงผล

| ตัวเลือก | หน่วยที่รับ | ค่าเริ่มต้น | กฎ |
|---|---|---|---|
| `--idss` | `mA`, `A`, `uA`, `µA` | `8mA` | > 0 |
| `--vp` | `V`, `mV` | `-4V` | < 0 |
| `--vdd` | `V` | `15V` | > 0 |
| `--rd`, `--rs`, `--rg` | `ohm`, `k`, `M` | `2k`, `1k`, `1M` | ≥ 0 |
| `--vgg` | `V` | `0` | ≤ 0 (0 = Self-Bias) |
| `--vgs` | `V`, `mV` | – | `VP ≤ VGS ≤ 0` |
| `--step` | `V` | `0.1` | > 0 |
| `--output` | path | `outputs/transfer_curve.png` | – |
| `--no-plot` | – | – | ไม่สร้างไฟล์กราฟ |

`RG` รับเข้าแต่ **ไม่ถูกใช้คำนวณ** เพราะ `IG ≈ 0` ทำให้ `VG = VGG` เสมอ
(โปรแกรมพิมพ์หมายเหตุไว้ในผลลัพธ์)

## ทดสอบ

```powershell
python -m unittest discover -s tests
```

ผลจริง: `Ran 67 tests in 2.606s — OK` (51 เคสของ CLI/model + 16 เคสของ web server/API — ดู [`docs/validation.md`](docs/validation.md))

## โครงสร้างโปรเจกต์

```
jfet-analyzer/
├── src/
│   ├── units.py        # แปลงหน่วย → SI และจัดรูปแบบผลลัพธ์
│   ├── jfet_model.py   # Shockley (piecewise) + Transfer Curve
│   ├── self_bias.py    # Bisection, Region, Residual, Ohmic reference
│   ├── web_server.py   # HTTP server (stdlib) + JSON API /api/solve
│   └── cli.py          # argparse + ตาราง + PNG
├── web/                # index.html — หน้าเว็บ interactive (HTML/CSS/JS ไฟล์เดียว)
├── tests/              # unittest 67 เคส (AC-01 … AC-13 + web server/API 16 เคส)
├── docs/               # ideas / design / validation
└── outputs/            # transfer_curve.png, example_gate_bias.png
```

## สมการที่ใช้

```
ID    = IDSS (1 − VGS/VP)²        เมื่อ  VP ≤ VGS ≤ 0
ID    = 0                          เมื่อ  VGS ≤ VP        (Cutoff)
VGS   = VGG − ID·RS               (VGG = 0 → Self-Bias)
VG    = VGG,  VS = ID·RS,  VD = VDD − ID·RD
VDS   = VDD − ID(RD + RS)
ผ่าน Saturation เมื่อ  VDS ≥ VGS − VP
```

## ข้อจำกัดของแบบจำลอง

1. **ไม่ครอบคลุมย่าน Ohmic/Triode** — เมื่อ `VDS < VGS − VP` โปรแกรมเตือนและให้ค่าอ้างอิงเทียบเท่านั้น
2. **`IDSS`/`VP` กระจายกว้างในอุปกรณ์จริง** — ผลคือค่าประมาณจากค่าเดียว ไม่ใช่การรับประกัน
3. **ไม่คิดผลอุณหภูมิ** — `IDSS` และ `|VP|` เปลี่ยนตามอุณหภูมิ
4. **ไม่รวม `λ`, `IGSS`, `V(BR)GSS`, `Ciss`, `Crss`** — ห้ามใช้ประเมินความถี่สูง/แรงดันพังทลาย
5. **Self-Bias สร้างได้เฉพาะ `VGSQ ≤ 0 V`** — ถ้าต้องการไบแอสอื่นต้องเปลี่ยนโครงสร้างวงจร

## ส่วนที่ AI ช่วย (AI-assisted disclosure)

- **Step 1 (Before AI)** และการเลือกขอบเขต: ผู้จัดทำเขียนเอง
- **Step 2**: AI ทำหน้าที่ reviewer (ไม่ใช่เจ้าของโปรเจกต์) — ข้อเสนอ 9 ข้อ ผู้จัดทำยอมรับ/ปฏิเสธเองใน `docs/ideas.md`
- **Step 3–6**: AI ร่างเอกสารและโค้ดตามที่ผู้จัดทำอนุมัติ ผู้จัดทำตรวจด้วยการคำนวณมือและการรันจริง (ดู `docs/validation.md`)
- **Step 7–8 (final review)**: Fresh-context review พบว่า `--rg` ติดลบไม่ถูกปฏิเสธผ่าน CLI และเส้น Bias ลากเกินโดเมนกราฟ → แก้ไขใน `94fb96c` พร้อม test (`--rg -1k` → exit 2) และเพิ่มชุดทดสอบเป็น 51 เคส
- **ส่วนเสริมหน้าเว็บ**: เพิ่ม `web/index.html` + `src/web_server.py` ตามคำสั่ง TA — static HTML/JS กับ HTTP server ที่ใช้ Python standard library เท่านั้น ไม่ใช้ Flask และเรียกใช้โมดูลคำนวณชุดเดิม พร้อม test ใหม่ 16 เคส (`31dad81`)
