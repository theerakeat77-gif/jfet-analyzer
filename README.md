# JFET Analyzer — FET Bias & Q-Point (Lab 05 + Lab 06)

**ENG29 2121 · Lab 05 / Lab 06 · Individual Project**

โปรแกรม Python สำหรับวิเคราะห์ **DC Bias & Q-point** ของทรานซิสเตอร์ FET (N-channel)
รองรับตามข้อกำหนด Lab 06: **JFET / d-MOSFET / e-MOSFET** และวิธีไบอัส
**Fixed Bias, Self-Bias, Voltage-Divider Bias, Drain-to-Gate Feedback Bias (e-MOSFET)**
พร้อมกราฟ **Transfer + Bias line** และ **DC Drain Load Line (VDS–ID)**, การตรวจย่านการทำงาน,
warnings, residual check และหน้าเว็บ interactive ที่ใช้โมดูลคำนวณเดียวกับฝั่ง server.

![Transfer curve](outputs/transfer_curve.png)

## ลิงก์ส่งงาน

- Repository: <https://github.com/theerakeat77-gif/jfet-analyzer>
- เอกสาร: [`docs/ideas.md`](docs/ideas.md) · [`docs/design.md`](docs/design.md) · [`docs/validation.md`](docs/validation.md)
- หลักฐานตรวจ Lab 06: [`outputs/lab06_validation.txt`](outputs/lab06_validation.txt)

## รันโปรแกรม (หน้าเว็บ)

> GitHub เก็บซอร์สโค้ด แต่ไม่รัน Python server ให้โดยตรง — ใช้ลิงก์/คำสั่งด้านล่างเพื่อรัน

- เปิดใน Codespaces: <https://codespaces.new/theerakeat77-gif/jfet-analyzer>
- หลังเปิด Codespaces/VS Code แล้วรัน:
  ```bash
  python src/web_server.py --port 8000
  ```
- จากนั้นเปิด: <http://127.0.0.1:8000/> (หรือกด Open in Browser ที่ Codespaces แจ้ง)

## สิ่งที่โปรแกรมทำ (Lab 06)

| ความสามารถ | รายละเอียด |
|---|---|
| อุปกรณ์ | N-channel JFET, Depletion MOSFET (d-MOSFET), Enhancement MOSFET (e-MOSFET) |
| วิธีไบอัส | Fixed Bias, Self-Bias, Voltage-Divider Bias (R1,R2), Drain-to-Gate Feedback Bias (EE09) |
| กรณีศึกษามาตรฐาน | EE01–EE09 (โหลดค่าตัวอย่างจาก Lab 06 handout ได้จากหน้าเว็บ) |
| ผลลัพธ์ | `IDQ, VGSQ, VDSQ, VG, VS, VD`, Operating Region, warnings, residual |
| กราฟ | Transfer Characteristic + Bias line (VGS–ID) และ DC Drain Load Line (VDS–ID) พร้อม Q-point |
| ตรวจความถูกต้อง | residual ของสมการอุปกรณ์และสมการ bias/KVL, ตรวจ Saturation/Cutoff/Ohmic |
| หน้าเว็บ | `web/index.html` + `src/web_server.py` (stdlib) — เลือก EE01–EE09/Custom, กรอกค่า, คำนวณใหม่ทุกครั้ง |

## สมการที่ใช้ (สรุป)

- JFET / d-MOSFET (Shockley): `ID = IDSS * (1 - VGS/VP)^2` (piecewise; d-MOSFET อนุญาต VGS เป็นบวกได้)
- e-MOSFET: `ID = K * (VGS - VT)^2` เมื่อ `VGS > VT` มิฉะนั้น `ID = 0`
- Bias relations:
  - Fixed: `VGS = VGG` (หรือ VG ที่กำหนด)
  - Self: `VGS = -ID*RS` (VG=0)
  - Voltage divider: `VG = VDD*R2/(R1+R2)`, `VGS = VG - ID*RS`
  - Drain feedback (EE09): `VGS = VDS = VDD - ID*RD` (source grounded, IG≈0)
- Load line: `VDS = VDD - ID*(RD+RS)`

## วิธีรัน

ต้องมี Python 3.10+ (แนะนำ Python ในเครื่อง/VS Code; ไม่ต้องติดตั้ง dependency เพิ่ม)

```powershell
# รันหน้าเว็บ (แนะนำสำหรับ Lab 06)
python src/web_server.py --port 8000
# เปิด http://127.0.0.1:8000/
```

เปิดหน้าเว็บแล้วเลือกกรณี EE01–EE09 หรือ Custom กรอกค่า แล้วกด **คำนวณ Q-point**  
ระบบจะแสดงผลลัพธ์, warnings, residual และกราฟ Transfer+Bias / DC Load Line

### CLI (Lab 05 / JFET Self-Bias legacy)

```powershell
python -m pip install -r requirements.txt
python src/cli.py --idss 8mA --vp -4V --vdd 15V --rd 2k --rs 1k
```

## การทดสอบ

```powershell
python -m unittest discover -s tests
```

ผลล่าสุดที่ตรวจ: `Ran 91 tests ... OK` (รวม Lab 05 + Lab 06 solver/web tests)

## โครงสร้างสำคัญ

- `src/fet_solver.py` — ตัวคำนวณ Lab 06 (JFET/d-MOSFET/e-MOSFET, EE01–EE09)
- `src/web_server.py` — stdlib web server + JSON API (`/api/analyze`, `/api/solve`, `/api/transfer`)
- `web/index.html` — หน้าเว็บ Lab 06
- `src/jfet_model.py`, `src/self_bias.py`, `src/units.py` — โมดูล Lab 05 เดิม (ยังใช้ได้)
- `tests/` — unit tests สำหรับ solver + web/API
- `docs/validation.md` — หลักฐานตรวจ EE01–EE09 / residual / error cases
- `outputs/lab06_validation.txt` — ผลรันกรณี EE01–EE09

## หมายเหตุ

- ค่าเริ่มต้นไม่ใส่หน่วย: V=V, mA, kΩ (K ใช้ mA/V² ในหน้าเว็บ)
- คำนวณภายในเป็น SI (A, V, Ω)
- ถ้าอินพุตไม่สมเหตุผลหรืออยู่นอกเงื่อนไขโมเดล โปรแกรมจะแสดง error/warning และไม่สรุปผลผิดบริบท
