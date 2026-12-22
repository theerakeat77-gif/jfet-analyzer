# Design — JFET Analyzer (Lab 05)

เอกสารนี้อธิบายข้อกำหนด (Requirements), สัญญา Input/Output (Data Contract),
โครงสร้างโปรแกรม (Architecture) และเหตุผลการตัดสินใจออกแบบของโครงงาน
**N-channel JFET: Transfer Characteristic + DC Bias Q-Point**

ขอบเขตวิศวกรรม: DC เท่านั้น, JFET N-channel หนึ่งชนิด, แบบจำลอง Shockley ใน
บริเวณ Pinch-off/Saturation ภายใต้สมมติฐานอุดมคติ (`IG ≈ 0`)
ที่มา: `docs/ideas.md` (Step 1–2)

โหมดไบแอส: **Self-Bias** (`VGG = 0`, `VGS = −ID·RS`) เป็นโหมดหลักตามใบงาน
และรองรับ **Gate/Fixed Bias** (`VGG < 0`) ผ่านพารามิเตอร์เดียวกัน
เพราะเป็นสมการชุดเดียวกัน (`VGS = VGG − ID·RS`) — ดู DD-07

---

## 1. Problem Statement

นักศึกษาต้องการตรวจสอบความสัมพันธ์ `ID`–`VGS` และหาจุดทำงาน (Q-point) ของวงจร
Self-Bias ได้อย่าง **ตรวจสอบย้อนกลับได้ด้วยสมการ** ไม่ใช่เชื่อผลจากโปรแกรม
หรือภาพกราฟที่ใครวาดให้

ปัญหาเดิมคือการคำนวณ Q-point ด้วยมือต้องแก้ระบบสมการที่เชื่อม `ID` กับ `VGS`
ผ่าน `VGS = −ID·RS` ซึ่งให้คำตอบได้สองราก และรากหนึ่งไม่มีความหมายทางฟิสิกส์
(`VGS < VP`) ผู้ใช้จึงคำนวณผิดหรือรายงานจุดทำงานที่ไม่มีอยู่จริงได้ง่าย

โปรแกรมนี้แก้ปัญหาโดยคำนวณ Transfer Curve, หา Q-point จากรากที่อยู่ในช่วง
`VP ≤ VGS ≤ 0` เท่านั้น และ **ตรวจเงื่อนไข Saturation** ก่อนอ้างว่าคำตอบใช้ได้

---

## 2. Functional Requirements

| ID | Requirement | Input | Output |
|---|---|---|---|
| FR-01 | คำนวณกระแส Drain จากสมการ Shockley และรายงานสถานะ | `IDSS` (A), `VP` (V), `VGS` (V) | `ID` (A) + `ACTIVE` / `CUTOFF` |
| FR-02 | สร้างชุดข้อมูล Transfer Curve หลายจุด | `IDSS`, `VP`, step คงที่ 0.1 V | `[(VGS, ID), ...]` ตั้งแต่ `VGS = VP` ถึง `0 V` |
| FR-03 | วาดกราฟ Transfer Curve พร้อมหน่วย | ข้อมูลจาก FR-02, `IDSS`, `VP`, Q-point | `outputs/transfer_curve.png` แกน `VGS (V)` / `ID (mA)` |
| FR-04 | แก้สมการไบแอสและหา Q-point | `VDD`, `RD`, `RS`, `VGG`, `IDSS`, `VP` | `IDQ` (A), `VGSQ` (V), `VDSQ` (V), `VD`, `VS` |
| FR-05 | ตรวจ Operating Region และออก Warning | ผลจาก FR-04 | สถานะ `SATURATION` / `OHMIC` / `CUTOFF` + คำเตือน |
| FR-06 | ตรวจความแม่นยำเชิงตัวเลขด้วย Residual | Q-point + พารามิเตอร์ | `res_Shockley` (A), `res_SelfBias` (V) + ผลผ่าน/ไม่ผ่าน (≤ 1e-9 SI) |
| FR-07 | แสดงผลเป็นตารางบน CLI พร้อมหน่วยคู่ (mA/µA/A, V/mV) และหมายเหตุ `RG` | พารามิเตอร์ทั้งหมด | ตารางค่าที่มีหน่วยครบ + path ของกราฟ |
| FR-08 | แปลงหน่วยที่ผู้ใช้กรอกเป็น SI ก่อนคำนวณ | ค่าที่มี suffix (`mA`, `uA`, `k`, `M`, …) | ค่าในหน่วย SI (`A`, `Ω`, `V`) |
| FR-09 | ปฏิเสธค่าอินพุตที่ไม่ถูกต้อง | ค่าที่ผิดกฎใน §4.1 | ข้อความ Error ระบุชื่อพารามิเตอร์ + exit code 2 (ไม่พิมพ์ตารางผลลัพธ์) |
| FR-10 | รายงานค่าอ้างอิงย่าน Ohmic เมื่อ Q-point หลุด Saturation | ผลจาก FR-04/FR-05 | `ID_ohmic`, `VDS_ohmic` ติดป้าย **"นอกแบบจำลอง — เพื่อเทียบเท่านั้น"** |

> FR-10 ไม่ใช่การขยายแบบจำลองหลัก: ค่า Shockley ยังเป็นคำตอบที่โปรแกรมรับรอง
> ค่า Ohmic ถูกคำนวณเพื่อให้ผู้อ่านเห็นว่าคำตอบนั้นคลาดเคลื่อนไปเท่าไร (DD-08)

## 3. Non-functional Requirements

| ID | Requirement |
|---|---|
| NFR-01 | **เก็บและคำนวณภายในเป็น SI (A, Ω, V) เท่านั้น** — แปลงหน่วยเฉพาะที่ขอบ (รับเข้า/แสดงผล) เพื่อไม่ให้ผสมหน่วยกลางการคำนวณ |
| NFR-02 | ใช้ Python Standard Library เป็นหลัก + `matplotlib` สำหรับกราฟเท่านั้น ไม่มี Web framework, ไม่มี ngspice, ไม่เรียกเครือข่าย |
| NFR-03 | ผลลัพธ์ deterministic — คำสั่งเดียวใน README ต้องสร้างผลและกราฟซ้ำได้เหมือนเดิม |
| NFR-04 | เมื่อ Validation ไม่ผ่าน โปรแกรมต้องไม่แสดงตาราง Q-point ที่ดูเหมือนสำเร็จ (Error ≠ Result) |
| NFR-05 | ไม่ clamp ค่าที่หลุดขอบเขต — รายงานค่าดิบตามสมการพร้อม Warning |
| NFR-06 | ทุกค่าที่พิมพ์ออกต้องมีหน่วยกำกับ และคำเตือนต้องอ้างเงื่อนไขเชิงตัวเลขที่ตรวจซ้ำได้ |

## 4. Input / Output Contract

### 4.1 Input

**รูปแบบค่า:** `<number><suffix>` เช่น `8mA`, `8000uA`, `2k`, `1M`, `15V`, `-4V`
ไม่ใส่ suffix = หน่วยเริ่มต้นของพารามิเตอร์นั้น (คอลัมน์ *ค่าเริ่มต้น*)

| พารามิเตอร์ | สัญลักษณ์ | หน่วยที่รับ | ค่าเริ่มต้น | ขอบเขตที่ยอมรับ | กฎ Validation |
|---|---|---|---|---|---|
| กระแสอิ่มตัว | `IDSS` | `mA`, `A`, `uA` | mA | `> 0` | `≤ 0` → Error |
| Pinch-off voltage | `VP` | `V`, `mV` | V | `< 0` | `≥ 0` → Error (N-channel ต้องมี `VP < 0`) |
| แรงดัน Gate–Source (โหมด Transfer) | `VGS` | `V`, `mV` | V | `VP ≤ VGS ≤ 0` | `VGS > 0` → Error นอกขอบเขตแบบจำลอง |
| แรงดันไฟเลี้ยง | `VDD` | `V` | V | `> 0` | `≤ 0` → Error |
| Drain resistor | `RD` | `ohm`, `k`, `M` | kΩ | `≥ 0` | `< 0` → Error |
| Source resistor | `RS` | `ohm`, `k`, `M` | kΩ | `≥ 0` | `< 0` → Error |
| Gate resistor | `RG` | `ohm`, `k`, `M` | kΩ | `≥ 0` | `< 0` → Error |
| Gate supply | `VGG` | `V`, `mV` | `0 V` | `≤ 0` | `> 0` → Error (Gate ต้องไม่ไบอัสบวก) |
| จำนวนจุดกราฟ | — | ไม่ใช่ input | step 0.1 V | — | สร้างอัตโนมัติจาก `VP` ถึง `0 V` |

> **`RG` ไม่มีผลต่อ Q-point** เพราะ `IG ≈ 0` ⇒ กระแสผ่าน `RG` = 0 ⇒ `VG = VGG` เสมอ
> โปรแกรมรับ `RG` เพื่ออธิบายวงจรให้ครบ และต้องพิมพ์หมายเหตุนี้ในผลลัพธ์

> **`VGG = 0` = Self-Bias ตามใบงาน** · `VGG < 0` = Gate/Fixed Bias (เช่น โจทย์ตัวอย่างในชั้นเรียน)
> ทั้งสองกรณีใช้ `VGS = VGG − ID·RS` สมการเดียวกัน

### 4.2 Output

| ค่า | หน่วยที่แสดง | ความหมาย |
|---|---|---|
| `ID` | mA (หรือ µA เมื่อ `< 1 mA`) | กระแส Drain ที่คำนวณได้จาก `VGS` |
| `IDQ` | mA (หรือ µA เมื่อ `< 1 mA`; และ A) | กระแส Drain ที่จุดทำงาน |
| `VGSQ` | V (และ mV) | แรงดัน Gate–Source ที่จุดทำงาน (`= VGG − IDQ·RS`) |
| `VDSQ` | V | แรงดัน Drain–Source (`= VDD − IDQ·(RD + RS)`) |
| `VG`, `VS`, `VD` | V | แรงดันแต่ละขั้วเทียบกราวด์ (`VG = VGG`) |
| `region` | — | `SATURATION` / `OHMIC` / `CUTOFF` |
| `res_Shockley` | A | `IDQ − IDSS(1 − VGSQ/VP)²` |
| `res_SelfBias` | V | `VGSQ − VGG + IDQ·RS` |
| `ID_ohmic`, `VDS_ohmic` | mA, V | เฉพาะเมื่อหลุด Saturation — ค่าอ้างอิงนอกแบบจำลอง (FR-10) |
| `warnings` | — | ลิสต์คำเตือนเมื่อแบบจำลองไม่ครอบคลุม |
| `outputs/transfer_curve.png` | — | กราฟ Transfer Curve + Bias Line + จุด Q |

### 4.3 กรณีที่ให้คำตอบอย่างน่าเชื่อถือไม่ได้

| เงื่อนไข | ผลที่ต้องรายงาน |
|---|---|
| `VDSQ < VGSQ − VP` | Warning: ไม่อยู่ใน Saturation (Ohmic/Triode) — ค่า Q-point ยังรายงานแต่ติดป้าย `OHMIC` + แสดงค่า Ohmic อ้างอิง (FR-10) |
| `IDQ < 1% IDSS` | Warning: ใกล้ Cutoff — จุดทำงานไวต่อความคลาดเคลื่อนของอุปกรณ์มาก |
| `VDSQ < 0` | Warning: แบบจำลองไม่ครอบคลุม (แรงดันไฟเลี้ยงต่ำหรือ `RD/RS` ใหญ่เกินไป) |
| `residual > 1e-9` (SI) | Warning: ผลคำนวณไม่ผ่านการตรวจแทนกลับ — ห้ามรายงานว่า "ผ่าน" |
| `VGS > 0` | Error: นอกขอบเขต Lab นี้ (ไม่ใช้สมการต่อ) |

---

## 5. Architecture / Data Flow

```mermaid
flowchart LR
    A["User Inputs<br/>CLI: IDSS, VP, VDD, RD, RS, RG, VGG, VGS"] --> U["Units<br/>parse suffix → SI (A, Ω, V)"]
    U --> B["Validate<br/>ranges / signs"]
    B -->|invalid| E["Error Message<br/>exit code 2"]
    B -->|valid| C["Transfer Model<br/>ID = IDSS(1 - VGS/VP)^2<br/>samples every 0.1 V"]
    B -->|valid| D["Bias Solver<br/>bisection on f(ID) = 0<br/>VGS = VGG - ID*RS"]
    C --> F["Curve Samples<br/>(VGS, ID)"]
    D --> G["Q-point<br/>IDQ, VGSQ, VDSQ"]
    G --> H["Region Check<br/>VDS >= VGS - VP ?"]
    G --> R["Residual Check<br/>Shockley + Bias"]
    H -->|OHMIC| O["Ohmic Reference<br/>(informational only)"]
    F --> I["Plot<br/>outputs/transfer_curve.png"]
    G --> I
    H --> J["Results Table<br/>+ Warnings"]
    R --> J
    O --> J
    I --> J
```

### 5.1 หน้าที่ของแต่ละโมดูล

| ไฟล์ | ฟังก์ชัน | รับ | คืน |
|---|---|---|---|
| `src/units.py` | `parse_quantity(text, kind, default_unit)` | `"2k"`, `"8000uA"`, `"15V"` + ชนิด (`current`/`voltage`/`resistance`) | ค่า float ในหน่วย SI |
| | `format_value(value_si, kind)` | ค่า SI + ชนิด | ข้อความพร้อมหน่วย (`mA`/`µA`, `V`, `Ω`/`kΩ`/`MΩ`) |
| `src/jfet_model.py` | `validate_transfer_inputs` | `IDSS`, `VP`, `VGS` (SI) | `None` หรือ raise `ValueError` |
| | `transfer_current` | `IDSS`, `VP`, `VGS` (SI) | `ID` (A) — คืน `0.0` เมื่อ Cutoff |
| | `transfer_curve` | `IDSS`, `VP`, `step=0.1` | `list[tuple[float, float]]` ของ `(VGS, ID)` |
| `src/self_bias.py` | `validate_bias_inputs` | `VDD`, `RD`, `RS`, `RG`, `VGG`, `IDSS`, `VP` | `None` หรือ raise `ValueError` |
| | `solve_bias` | `VDD`, `RD`, `RS`, `VGG`, `IDSS`, `VP`, `rg_ohm=0.0` | `QPoint` dataclass |
| | `_bisect_current` (internal) | `VDD`, `RD`, `RS`, `VGG`, `IDSS`, `VP` | `IDQ` (A) — Bisection บน `[0, IDSS]` |
| | `classify_region` | `VGSQ`, `VDSQ`, `VP`, `IDQ`, `IDSS` | `(region, warnings)` |
| | `residuals` | `QPoint`, `IDSS`, `VP`, `RS`, `VGG` | `(res_shockley, res_bias)` |
| | `ohmic_reference` | `VDD`, `RD`, `RS`, `VGG`, `IDSS`, `VP` | `(ID, VDS)` หรือ `None` |
| `src/cli.py` | `main` | `argv` | ตารางผลลัพธ์ + ไฟล์กราฟ (exit 0 / 2) |
| | `plot_transfer_curve` | curve, Q-point, params, path | เขียน PNG |
| `src/web_server.py` | `solve_payload(payload)` | JSON payload (`IDSS`, `VP`, `VDD`, `RD`, `RS`, `RG`, `VGG`, `step`) | JSON ผลลัพธ์ (`display`, `qpoint`, `curve`, `warnings`) หรือ raise `ValueError` |
| | `create_server(host, port)` | `host`, `port` | `ThreadingHTTPServer` — `GET /` (หน้าเว็บ), `POST /api/solve` |
| `web/index.html` | ฟอร์ม + fetch `/api/solve` | ค่าที่ผู้ใช้กรอก (suffix ตาม CLI) | ตาราง Q-point, Region badge, Warning, Residual, กราฟ Canvas |

---

## 6. Design Decisions (และเหตุผล)

### DD-01 · เลือก Root ด้วย Bisection ไม่เลือกจากสูตรกำลังสอง

สมการไบแอสให้สมการกำลังสองที่มีสองรากที่อยู่ในช่วง `0 ≤ ID ≤ IDSS`
แต่รากที่สูงกว่าสอดคล้องกับ `VGS < VP` ซึ่งเป็นบริเวณ Cutoff ไม่ใช่คำตอบทางฟิสิกส์
Bisection บนช่วง `[0, IDSS]` โดยให้ `f(ID) = ID − transfer_current(VGS = VGG − ID·RS)`
มี `f(0) ≤ 0` และ `f(IDSS) ≥ 0` เสมอ จึงลู่เข้าหา **รากแรก (รากต่ำสุด)**
ซึ่งเป็นรากเดียวที่อยู่ในช่วง `VP ≤ VGS ≤ 0` และอธิบายได้ด้วยหลักการ ไม่ใช่การเดา
สูตรกำลังสองยังใช้เป็น **วิธีตรวจสอบอิสระ** ใน `docs/validation.md`

> **ข้อบังคับในการเขียนโค้ด:** `f(ID)` ต้องเรียก `transfer_current` แบบ **piecewise**
> (คืน `0` เมื่อ `VGS ≤ VP`) ไม่ใช่พหุนามดิบ `IDSS(1 − VGS/VP)²`
> เพราะพหุนามดิบจะเพิ่มขึ้นอีกครั้งเมื่อ `VGS < VP` ทำให้ `f(IDSS) < 0`
> และ Bisection **ล้มเหลว** — ตรวจพบตอนทดลอง AC-10 (`RS = 1 MΩ`) และ AC-12 (`VGG = −9 V`)
> ซึ่งเป็นเคสที่ Q-point อยู่ใกล้/ที่ Cutoff พอดี

### DD-02 · ไม่ Clamp ค่าที่หลุดขอบเขต

ตามแนวทางเดียวกับ Lab 02 โปรแกรมรายงานค่าดิบที่คำนวณได้และติด Warning
แทนการปรับค่าให้ดูสมเหตุสมผล เพราะการ clamp จะซ่อนความจริงว่าผู้ใช้ออกแบบไบอัสผิด

### DD-03 · หน่วยภายในเป็น SI + แปลงที่ขอบเท่านั้น

ใบงานเตือนว่าห้ามผสมระบบหน่วย และปัญหาที่ระบุใน Before AI คือ "สับสนหน่วย"
โปรแกรมจึงรับ `mA/A/µA` และ `Ω/kΩ/MΩ` ได้ (ตามที่ผู้ใช้มีจริงในดาต้าชีต)
แต่ **แปลงเป็น SI ทันทีที่ชั้น `units.py`** แล้วคำนวณด้วย `A, Ω, V` ล้วน
การแสดงผลจึงแปลงกลับเป็น `mA`/`V` คู่กับ SI เพื่อให้อ่านง่ายและตรวจซ้ำได้

### DD-04 · แยก Validation ออกจาก Calculation

ชั้นคำนวณไม่รู้จัก CLI/การพิมพ์ผล จึงทดสอบแยกได้ และไม่ปนเรื่อง I/O กับคณิตศาสตร์

### DD-05 · `RG` รับเข้าแต่ไม่ใช้คำนวณ

`IG ≈ 0` ทำให้ `RG` ไม่มีผลต่อ DC Q-point การรับค่าไว้ทำให้ผลลัพธ์อธิบายวงจรได้ครบ
และโปรแกรมต้องพิมพ์หมายเหตุ (`RG = … (ไม่ใช้คำนวณ เพราะ IG ≈ 0)`) เพื่อไม่ให้ผู้ใช้
เข้าใจผิดว่าเปลี่ยน `RG` แล้ว Q-point ขยับ — เป็นการเปลี่ยนข้อจำกัดให้เป็นสิ่งที่เห็นได้

### DD-06 · ตรวจผลด้วย Residual ไม่ใช่เชื่อ Solver

Bisection ให้คำตอบ "ใกล้เคียง" ตาม tolerance ที่เลือก โปรแกรมจึงแทน `IDQ, VGSQ`
กลับลงทั้งสองสมการแล้วรายงาน residual ทุกครั้ง ผลรวม residual ที่โตผิดปกติ
คือสัญญาณว่า Solver หรือการแปลงหน่วยมีปัญหา และต้องขึ้น Warning ไม่ใช่รายงานผ่าน

### DD-07 · เพิ่ม `VGG` เพื่อรองรับโจทย์ Fixed Bias ด้วยสมการเดิม

โจทย์ตัวอย่างในชั้นเรียนเป็น Gate Bias (`VDD = 16 V`, `RD = 2 kΩ`, `RG = 1 MΩ`,
แบตเตอรี่ 2 V ที่ Gate, ไม่มี `RS`) ซึ่งให้ `VGS = −2 V` คงที่
ถ้าโปรแกรมรองรับเฉพาะ `VG = 0` จะตอบโจทย์นี้ไม่ได้เลย (`RS = 0` ⇒ `VGS = 0`)

การเพิ่ม `VGG` (ค่าเริ่มต้น 0) ทำให้ `VGS = VGG − ID·RS` ครอบทั้งสองโหมด
โดย **Self-Bias ยังเป็นค่าเริ่มต้นและเป็นโหมดที่ทดสอบตามใบงาน**
ไม่มีการเพิ่มสมการใหม่ และไม่กระทบ Bisection (ช่วง `[0, IDSS]` ยังใช้ได้)

### DD-08 · ค่า Ohmic เป็น "ข้อมูลอ้างอิง" ไม่ใช่คำตอบ

เมื่อ Q-point หลุด Saturation แบบจำลอง Shockley ใช้ไม่ได้ โปรแกรมจึงต้องบอก
**ว่าใช้ไม่ได้** ไม่ใช่เงียบ ๆ คืนค่าเดิม แต่ผู้ใช้อ่านตัวเลขนั้นไม่รู้ว่าคลาดไปเท่าไร
จึงคำนวณคำตอบย่าน Ohmic (`ID = (IDSS/VP²)[2(VGS−VP)VDS − VDS²]`) มาแสดงคู่กัน
โดยติดป้ายชัดเจนว่า **นอกแบบจำลอง** และ **ไม่ถูกใช้แทนค่า Shockley**
ผลลัพธ์หลักยังเป็นค่าตามสมการที่ใบงานกำหนดเสมอ

---

## 7. Acceptance Criteria

| ID | Input | Expected Behavior |
|---|---|---|
| AC-01 | `IDSS = 8 mA`, `VP = −4 V`, `VGS = 0 V` | `ID = 8.000 mA` (±0.001) — กระแสที่ `VGS = 0` ต้องเท่ากับ `IDSS` |
| AC-02 | `IDSS = 8 mA`, `VP = −4 V`, `VGS = −4 V` | `ID = 0.000 mA` — Cutoff |
| AC-03 | `IDSS = 8 mA`, `VP = −4 V`, `VGS = −2 V` | `ID = 2.000 mA` ตาม Shockley (`8 × (1 − 0.5)²`) |
| AC-04 | `VDD = 15 V`, `RD = 2 kΩ`, `RS = 1 kΩ`, `VGG = 0`, `IDSS = 8 mA`, `VP = −4 V` | `IDQ = 2.000 mA`, `VGSQ = −2.000 V`, `VDSQ = 9.000 V`, `region = SATURATION`, ไม่มี Warning |
| AC-05 | เปลี่ยนเฉพาะ `VDD = 6 V` จาก AC-04 | `VDSQ = 0.000 V` และมี Warning ว่าไม่อยู่ใน Saturation |
| AC-06 | `VP = +4 V` หรือ `VGS = +1 V` | Error ชัดเจน ระบุพารามิเตอร์ ไม่พิมพ์ตาราง Q-point (exit 2) |
| AC-07 | `--idss 8000uA --rd 2000ohm --rs 1k --vp -4000mV` (ค่าเท่า AC-04 แต่หน่วยต่างกัน) | ได้ Q-point ชุดเดียวกับ AC-04 ทุกหลัก — พิสูจน์ว่าไม่มีการผสมหน่วย |
| AC-08 | เปลี่ยน `RG` จาก `1k` เป็น `10M` (ค่าเดียวกับ AC-04) | Q-point ไม่เปลี่ยนเลย และมีหมายเหตุว่า `RG` ไม่ถูกใช้คำนวณ |
| AC-09 | รัน AC-04 แล้วอ่านค่า residual | `\|res_Shockley\| ≤ 1e-9 A` และ `\|res_SelfBias\| ≤ 1e-9 V` |
| AC-10 | `RS = 1 MΩ` (ไบอัสใกล้ Cutoff) | `IDQ ≈ 0.0039 mA` (≈ 0.05% ของ `IDSS`) และมี Warning "ใกล้ Cutoff" — ห้ามรายงานผลโดยไม่มีคำเตือนนี้ |
| AC-11 | โจทย์ตัวอย่าง: `VDD = 16 V`, `RD = 2 kΩ`, `RS = 0`, `RG = 1 MΩ`, `VGG = −2 V`, `IDSS = 10 mA`, `VP = −8 V` | `IDQ = 5.625 mA`, `VGSQ = −2.000 V`, `VDSQ = 4.750 V`, `region = OHMIC` + Warning; ค่าอ้างอิง Ohmic `≈ 5.481 mA / 5.039 V` (ยอมรับ ±0.01) |
| AC-12 | `VGG = −9 V` (`< VP = −8 V`) | `region = CUTOFF`, `IDQ ≈ 0`, Warning — ไม่หารด้วยศูนย์/ไม่ติดลบ |
| AC-13 | ไม่ส่ง `--vgg` เลย | เท่ากับ `VGG = 0` ⇒ ผลตรงกับ AC-04 (Self-Bias ยังเป็นค่าเริ่มต้น) |

**การตรวจรับ:** ทุกข้อใน AC ถูกทำให้เป็น test อัตโนมัติใน `tests/` และมีผลรันจริง
บันทึกใน `docs/validation.md` (Expected vs Observed)

---

## 8. Out-of-Scope

| สิ่งที่ไม่ทำ | เหตุผล |
|---|---|
| AC analysis, Bode plot, Transient | ใบงานกำหนด DC เท่านั้น |
| MOSFET / P-channel JFET / JFET หลายตัว | กำหนด N-channel หนึ่งชนิด |
| Voltage-Divider Bias | ไบแอสอีกโครงสร้าง ต้องออกแบบ input ชุดใหม่ |
| SPICE / ngspice | ไม่จำเป็นต่อการเรียนรู้ และเพิ่ม dependency |
| Web UI / Flask / JavaScript / GUI | ใบงานระบุว่าไม่บังคับและไม่อยู่ใน Scope ของ Requirements หลัก; **ส่วนเสริมตามคำสั่ง TA:** `web/index.html` + `src/web_server.py` (static HTML/JS + Python standard library, ไม่ใช้ Flask) เรียกใช้โมดูลคำนวณชุดเดิม ไม่กระทบ CLI หรือ AC-01…AC-13 |
| Temperature sweep | ต้องมีแบบจำลองการเปลี่ยน `IDSS`/`VP` ตามอุณหภูมิ ซึ่งไม่มีในดาต้าชีตทั่วไป — บันทึกเป็นข้อจำกัด |
| Monte Carlo / ช่วงกระจายของ `IDSS`, `VP` | ต้องมีข้อมูลการกระจายจริงของอุปกรณ์ถึงจะมีความหมาย — บันทึกเป็นข้อจำกัด |
| Interactive plot | เกินเวลาคาบ 3 ชั่วโมง |

---

## 9. Design Approval

**Design reviewed and approved by me.**

เหตุผลที่เลือกโครงสร้างนี้: แยก `jfet_model.py` (Transfer) ออกจาก `self_bias.py`
(Q-point) ทำให้ตรวจ Transfer ผ่าน AC-01 ถึง AC-03 ได้ก่อนที่ Q-point จะถูกเขียน
และทำให้ Bisection กับ Region Check อยู่ที่เดียว คนอ่านจึงตรวจย้อนกลับได้ว่า
Warning มาจากเงื่อนไขใด ไม่ได้มาจากการเดาในชั้นแสดงผล

การแยก `units.py` ออกมาเพราะ AC-07 ต้องพิสูจน์ได้ว่าโปรแกรมแปลงหน่วยถูก
ถ้าฝังการแปลงไว้ใน CLI จะทดสอบแยกไม่ได้และพลาดง่าย

โครงสร้าง 4 โมดูล (`units`, `jfet_model`, `self_bias`, `cli`) เป็นขนาดที่พอดีกับคาบเดียว
ถ้ารวมเป็นไฟล์เดียวจะทดสอบแยกส่วนไม่ได้ ถ้าแยกมากกว่านี้จะเกินความจำเป็นของ PoC

## Lab 06 Extension (implemented)

Lab 06 extends the Lab 05 JFET analyzer in the same repository.

- New solver: src/fet_solver.py (pure Python, SI units) supports N-channel JFET, d-MOSFET, e-MOSFET.
- Bias modes: fixed, self, voltage-divider (R1/R2), drain-to-gate feedback (e-MOSFET).
- Standard cases: EE01-EE09 defaults from handout (case_defaults()).
- Transfer models:
  - Shockley: ID = IDSS*(1-VGS/VP)^2 (JFET: VGS <= 0; d-MOSFET allows VGS > 0)
  - Square-law: ID = K*(VGS-VT)^2 for VGS > VT (e-MOSFET)
- Outputs: IDQ, VGSQ, VDSQ, VG, VS, VD, region, warnings, residuals, transfer/load-line graph data.
- Web: web/index.html + src/web_server.py /api/analyze provides EE01-EE09 selection, editable inputs, transfer+bias graph and DC drain load line graph.
- Validation: python -m unittest discover -s tests (91 tests OK) and outputs/lab06_validation.txt.
