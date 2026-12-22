# JFET Analyzer (N-channel Self-Bias) — PoC

โปรแกรม Python แบบ CLI สำหรับนักศึกษาปริญญาตรีวิศวกรรมไฟฟ้า/อิเล็กทรอนิกส์  
ใช้คำนวณ **Transfer Characteristic (ID–VGS)** และจุดทำงาน **DC Self-Bias (Q-point)** ของ JFET ชนิด N-channel  
พร้อมตรวจสอบย้อนกลับ (substitution check) และเตือนเมื่อผลอยู่นอกช่วงสมมติฐานของแบบจำลอง

## คุณสมบัติ
- รับอินพุตผ่าน Terminal (CLI) ทีละค่า
- คำนวณและแสดง `VGSQ`, `IDQ`, `VDSQ` พร้อมหน่วย
- พล็อตกราฟ Transfer Curve (`ID` vs `VGS`) พร้อมจุด Q-point (matplotlib)
- ตรวจอินพุตผิดแล้วแสดง `โปรดใส่คำตอบใหม่`
- ตรวจเงื่อนไขโมเดล (เช่น saturation โดยประมาณ) แล้วแสดง warning เมื่อไม่ผ่าน
- หน่วยที่ล็อกใช้ทั้งระบบ: `mA`, `V`, `kΩ` (สอดคล้องกัน: `mA * kΩ = V`)

## โครงสร้างโปรเจกต์
```text
jfet-analyzer/
├── README.md
├── main.py
├── run_jfet_analyzer.bat
├── src/
│   ├── jfet_model.py      # Transfer curve / Shockley model
│   └── self_bias.py       # Self-bias Q-point solver + model checks
├── docs/
│   ├── ideas.md           # Before AI + AI Review
│   ├── design.md          # Requirements, I/O contract, diagram
│   └── validation.md      # Manual/actual validation cases
└── outputs/
    └── transfer_curve.png # กราฟที่สร้างจากโปรแกรม
```

## วิธีติดตั้ง
### 1) ติดตั้ง Python 3
ตรวจสอบเวอร์ชัน:
```powershell
python --version
```

### 2) ติดตั้ง matplotlib (สำหรับกราฟ)
```powershell
python -m pip install matplotlib
```

> ถ้าเครื่องมี Python หลายเวอร์ชัน อาจใช้ `python3` แทน `python`

## วิธีรันโปรแกรม
รันจากโฟลเดอร์โปรเจกต์:

```powershell
cd C:\Users\B6810177\Documents\jfet-analyzer
python main.py
```

หรือบน Windows ดับเบิลคลิก:
- `run_jfet_analyzer.bat`

## อินพุตที่โปรแกรมรับ (หน่วย)
| ค่า | ความหมาย | หน่วย | เงื่อนไข |
|---|---|---:|---|
| `IDSS` | Drain current ที่ `VGS=0` | mA | `IDSS > 0` |
| `VP` (`VGS(off)`) | Pinch-off voltage (N-channel) | V | `VP < 0` |
| `VDD` | แรงดันเลี้ยง DC | V | `VDD > 0` |
| `RD` | ตัวต้านทานเดรน | kΩ | `RD >= 0` |
| `RS` | ตัวต้านทานซอร์ส (self-bias) | kΩ | `RS > 0` |

ถ้าป้อนค่าไม่ถูกต้อง โปรแกรมจะแสดง: `โปรดใส่คำตอบใหม่`

## ตัวอย่าง Input / Output (จากการรันจริง)

### ตัวอย่างที่ 1 — Transfer + Self-Bias (กรณีปกติ PASS)
**Input**
```text
IDSS (mA) = 8
VP/VGS(off) (V) = -4
คำนวณ Self-Bias Q-point ต่อไหม? = Y
VDD (V) = 15
RD (kOhm) = 2
RS (kOhm) = 1
```

**Output (ย่อ/ตัวอย่างจริง)**
```text
[STEP 5] ใส่ค่าหลักสำหรับ Transfer Curve
ใส่ IDSS (mA) > 0 : 8
ใส่ VP/VGS(off) (V) < 0 : -4

┌─ ผลลัพธ์ Transfer Curve (ติ๋มๆ) ─┐
  IDSS = 8 mA,  VP = -4 V
  ช่วงกราฟ: VGS = -4 V ถึง 0 V
  ที่ VGS = 0 V   -> ID = 8.000000 mA (ควรเท่ากับ IDSS)
  ที่ VGS = VP    -> ID = 0.000000 mA (cutoff)
└──────────────────────────────────┘

[STEP 6] ใส่ค่าวงจร Self-Bias
ใส่ VDD (V) > 0 : 15
ใส่ RD (kOhm) >= 0 : 2
ใส่ RS (kOhm) > 0 : 1

┌─ ผลลัพธ์ Self-Bias Q-point (น่ารักแต่จริงจัง) ─┐
  อินพุต: IDSS=8 mA, VP=-4 V, VDD=15 V, RD=2 kOhm, RS=1 kOhm
  VGSQ = -2.000000 V
  IDQ  = 2.000000 mA
  VDSQ = 9.000000 V
  --- ตรวจสอบย้อนกลับ (substitution check) ---
  ID จาก Shockley(VGSQ) = 2.000000000 mA
  ID จาก bias (-VGSQ/RS)= 2.000000000 mA
  error(ID)  = 0.000e+00 mA
  error(VGS) = 0.000e+00 V
  --- สถานะโมเดล ---
  สถานะ: PASS (อยู่ในช่วงสมมติฐานของโมเดลที่ใช้) ✓
└──────────────────────────────────────────────────┘
```

### ตัวอย่างที่ 2 — กรณี VDD ต่ำ (คำนวณได้ แต่มี WARNING)
**Input**
```text
IDSS=8, VP=-4, VDD=6, RD=2, RS=1
```

**Output (ย่อ/ตัวอย่างจริง)**
```text
VGSQ = -2.000000 V
IDQ  = 2.000000 mA
VDSQ = 0.000000 V
⚠ สถานะ: ผ่านการคำนวณ แต่ไม่ผ่านการตรวจเงื่อนไขโมเดล
⚠ VDSQ ไม่ผ่านเงื่อนไข saturation โดยประมาณ (VDS >= VGS - VP) เพราะ VDSQ=0.000000 V < 2.000000 V; แบบจำลองนี้อาจไม่ครอบคลุมกรณีนี้
```

### ตัวอย่างที่ 3 — อินพุตผิด
**Input**
```text
IDSS = abc
IDSS = 8
VP = 0
VP = -4
```

**Output (ย่อ)**
```text
ใส่ IDSS (mA) > 0 : abc
โปรดใส่คำตอบใหม่
ใส่ IDSS (mA) > 0 : 8
ใส่ VP/VGS(off) (V) < 0 : 0
โปรดใส่คำตอบใหม่
```

## สมการที่ใช้ (สรุป)
- Shockley (N-channel, ช่วงใช้งาน): `ID = IDSS * (1 - VGS/VP)^2` สำหรับ `VP <= VGS <= 0`
- Cutoff: `VGS <= VP` -> `ID = 0`
- Self-bias DC: `VGS = -ID * RS` (เพราะ `VG≈0`, `IG≈0`)
- DC load: `VDS = VDD - ID * (RD + RS)`
- เงื่อนไข saturation โดยประมาณ: `VDS >= VGS - VP`

## ข้อจำกัดของแบบจำลอง
- รองรับเฉพาะ N-channel JFET self-bias พื้นฐาน (DC)
- ไม่รองรับ p-channel, voltage-divider bias, AC analysis, transient
- ใช้ Shockley equation แบบ ideal ไม่รวมผลอุณหภูมิ/พารามิเตอร์จริงของอุปกรณ์
- หากเงื่อนไขโมเดลไม่ผ่าน โปรแกรมยังแสดงค่าคำนวณแต่จะแจ้ง WARNING ชัดเจน (ไม่ใช่ false success)

## เอกสารประกอบ
- `docs/ideas.md` — แนวคิดก่อนใช้ AI + AI review
- `docs/design.md` — Requirements / I-O contract / Architecture diagram
- `docs/validation.md` — กรณีตรวจสอบผล (J1-J6) พร้อม manual calculation


---

## Lab 06 (ต่อยอด)
มีโปรแกรม Interactive สำหรับ Lab 06 รองรับ 3 ตระกูล FET (JFET, d-MOSFET, e-MOSFET):
- Web UI (แนะนำ): `python lab06_web.py` แล้วเปิด `http://127.0.0.1:8006` (หรือดับเบิลคลิก `run_lab06_web.bat`)
- Desktop GUI (Tkinter): `python lab06_app.py` (หรือดับเบิลคลิก `run_lab06.bat`)
- เอกสารออกแบบ: `docs/design_lab06.md`
- สรุปใช้งาน: `README_LAB06.md`
