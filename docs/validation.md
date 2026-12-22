# Validation — Lab 05 + Lab 06

## สรุป

- Lab 05 (JFET transfer + self-bias): ฟังก์ชันเดิมยังผ่านชุดทดสอบเดิม
- Lab 06 (EE01–EE09, JFET/d-MOSFET/e-MOSFET): เพิ่ม `fet_solver` + `/api/analyze` + หน้าเว็บใหม่ และทดสอบผ่าน
- คำสั่งตรวจล่าสุด: `python -m unittest discover -s tests`
- ผลล่าสุด: **Ran 91 tests in ~3.6s — OK**

## Lab 06 — กรณีอ้างอิง EE01–EE09 (จาก handout)

ผลคำนวณจริงจาก `src/fet_solver.py` (บันทึกที่ `outputs/lab06_validation.txt`):

| Case | Device / Bias | IDQ (mA) | VGSQ (V) | VDSQ (V) | VG (V) | VS (V) | VD (V) | Region | Residual |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| EE01 | JFET Fixed | 2.0000 | -2.0000 | 12.0000 | -2.0000 | 0.0000 | 12.0000 | SATURATION | pass |
| EE02 | JFET Self | 2.0000 | -2.0000 | 9.0000 | 0.0000 | 2.0000 | 11.0000 | SATURATION | pass |
| EE03 | JFET Divider | 4.1270 | -1.1270 | 6.7460 | 3.0000 | 4.1270 | 10.8730 | SATURATION | pass |
| EE04 | d-MOS Fixed | 12.5000 | 1.0000 | 8.7500 | 1.0000 | 0.0000 | 8.7500 | SATURATION | pass |
| EE05 | d-MOS Self | 3.0557 | -1.5279 | 10.4164 | 0.0000 | 1.5279 | 11.9443 | SATURATION | pass |
| EE06 | d-MOS Divider | 11.2660 | 0.7468 | 7.1138 | 3.0000 | 2.2532 | 9.3670 | SATURATION | pass |
| EE07 | e-MOS Fixed | 4.0000 | 4.0000 | 7.0000 | 4.0000 | 0.0000 | 7.0000 | SATURATION | pass |
| EE08 | e-MOS Divider | 2.0000 | 4.0000 | 10.0000 | 5.0000 | 1.0000 | 11.0000 | SATURATION | pass |
| EE09 | e-MOS Feedback | 4.0000 | 4.0000 | 4.0000 | 4.0000 | 0.0000 | 4.0000 | SATURATION | pass |

หมายเหตุ: ค่า EE01–EE03, EE07–EE09 ตรงกับตัวอย่างคำนวณใน handout (IDQ/VGSQ/VDSQ/VG/VD/VS). EE04–EE06 เป็น depletion MOSFET (อนุญาต VGS>0) ได้ผลสอดคล้องสมการ Shockley+KVL และผ่าน residual.

## Residual / Verification

สำหรับทุกกรณี EE01–EE09:
- `res_device` (สมการอุปกรณ์) = 0 หรือระดับเชิงตัวเลข ~1e-18 ถึง 1e-19 A
- `res_bias` (สมการ bias/KVL) = 0.000e+00 V
- เกณฑ์ผ่าน: `|res_device| <= 1e-6`, `|res_bias| <= 1e-6`

## Boundary / Warning cases (ตัวอย่าง)

- e-MOSFET cutoff: EE07 แต่ตั้ง `VGG=1V` (< VT=2V) → `CUTOFF`, `IDQ=0.000 mA`, warning แสดงสถานะ cutoff (ทดสอบใน `tests/test_fet_solver.py` และ `tests/test_web_server.py`)
- อินพุตผิด: `VP=+4V` สำหรับ JFET → HTTP 400 / ValueError พร้อมข้อความระบุ field (`VP`) และไม่แสดงผลลัพธ์ (Error ≠ Result)
- JFET fixed bias กับ VGG>0 → ถูกปฏิเสธ (ไม่สมเหตุผลสำหรับ reverse-biased gate)

## Web/API evidence

- Endpoint: `POST /api/analyze` รับ JSON พารามิเตอร์และคืนผล Q-point + transfer/load-line data
- Endpoint เดิมยังคงอยู่: `/api/solve` (Lab 05), `/api/transfer`
- UI: เลือก EE01–EE09, แก้ค่า, กดคำนวณใหม่ทุกครั้ง, แสดงกราฟ Transfer+Bias และ DC Load Line พร้อม Q-point
- Web/API tests: `tests/test_web_server.py` ครอบคลุม status code, JSON shape, error case, EE02/EE07/EE09 reference

## Lab 05 compatibility

ชุดทดสอบ Lab 05 เดิมยังผ่านทั้งหมด (units, jfet model, self-bias, CLI, web server เดิม) รวมอยู่ใน 91 tests เดียวกัน.

## Lab 06 Web Screenshots (EE01-EE09)

Captured from the running local web UI (python src/web_server.py) and saved as:
- outputs/screenshots/Lab06_EE01.png ... outputs/screenshots/Lab06_EE09.png

Each screenshot shows the selected case, computed Q-point (IDQ/VGSQ/VDSQ/VG/VD/VS), region, residual check, and both graphs (Transfer+Bias, DC Load Line).
