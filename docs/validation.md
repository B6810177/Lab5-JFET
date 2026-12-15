# Validation — JFET Analyzer (N-channel Self-Bias)

> บันทึกการตรวจผลจริงจากการรันโปรแกรม/ฟังก์ชันจริง (ไม่ใช่ภาพวาดจาก AI)  
> วันที่ตรวจ: 2026-12-15  
> เครื่อง/สภาพแวดล้อม: Python 3.12.10, matplotlib 3.11.2, Windows (CLI)

## วิธีตรวจที่ใช้
- รันโปรแกรมจริงด้วย `python main.py` (CLI) สำหรับเคสปกติ/เตือน/อินพุตผิด
- ตรวจค่าคำนวณอ้างอิงด้วยฟังก์ชันจริงในโปรเจกต์ (`shockley_id`, `calculate_self_bias_q_point`) และคำนวณมือประกอบ 1 กรณี Transfer + 1 กรณี Self-Bias
- หน่วยที่ใช้ทั้งระบบ: `ID` (mA), `VGS/VDS/VDD/VP` (V), `R` (kΩ) (สอดคล้องกันเพราะ mA*kΩ = V)

## การคำนวณอ้างอิง (แสดงอย่างน้อย 1 Transfer + 1 Self-Bias)

### A) Transfer (J3) — คำนวณมือด้วย Shockley equation
สมการ: `ID = IDSS * (1 - VGS/VP)^2` (ช่วง `VP <= VGS <= 0`, N-channel)

อินพุต: `IDSS = 8 mA`, `VP = -4 V`, `VGS = -2 V`  
แทนค่า:
- `1 - (VGS/VP) = 1 - ((-2)/(-4)) = 1 - 0.5 = 0.5`
- `(0.5)^2 = 0.25`
- `ID = 8 * 0.25 = 2.0 mA`

**Expected (manual):** `ID = 2.0 mA`

### B) Self-Bias (J4) — คำนวณอ้างอิงและอธิบายการเลือกราก
สมการที่ใช้:
- Shockley: `ID = IDSS * (1 - VGS/VP)^2`
- Self-bias (gate grounded, IG≈0): `VGS = -ID * RS`  => `ID = -VGS/RS`
- Load line/DC: `VDS = VDD - ID * (RD + RS)`

อินพุต: `VDD=15 V, RD=2 kΩ, RS=1 kΩ, IDSS=8 mA, VP=-4 V`  
แทนค่าเพื่อหาจุดตัด (เลือกคำตอบที่อยู่ในช่วงฟิสิกส์ `VP <= VGS <= 0`):
- จาก self-bias: `VGS = -ID*1 = -ID` (หน่วยสอดคล้อง: mA*kΩ=V) ดังนั้น `ID = -VGS`
- แทนใน Shockley: `-VGS = 8 * (1 - VGS/(-4))^2 = 8 * (1 + VGS/4)^2`
- ให้ `x = VGS` (V): `-x = 8*(1 + x/2 + x^2/16) = 8 + 4x + 0.5x^2`
- ย้ายข้าง: `0.5x^2 + 5x + 8 = 0` => คูณ 2: `x^2 + 10x + 16 = 0`
- แยกตัวประกอบ: `(x + 2)(x + 8) = 0` => `x = -2` หรือ `x = -8`

**การเลือกรากที่ถูกต้อง:** ต้องอยู่ในช่วงฟิสิกส์ `VP <= VGS <= 0` คือ `-4 <= VGS <= 0`  
- `VGS = -2 V` ✅ (อยู่ในช่วง)  
- `VGS = -8 V` ❌ (นอกช่วง; ต่ำกว่า VP มาก)

ดังนั้นเลือก `VGSQ = -2 V`, `IDQ = -VGSQ/RS = 2 mA`  
`VDSQ = VDD - IDQ*(RD+RS) = 15 - 2*(2+1) = 15 - 6 = 9 V`

ตรวจเงื่อนไข saturation โดยประมาณ: `VDS >= VGS - VP`  
`VGS - VP = -2 - (-4) = 2 V` และ `VDSQ = 9 V >= 2 V` ✅

**Expected (manual/reference):** `VGSQ=-2 V, IDQ=2 mA, VDSQ=9 V`, อยู่ในช่วง saturation

## ตารางผลการตรวจ (อย่างน้อย 4 cases)

| Case | Input / เงื่อนไข | Expected (จากสมการ/เงื่อนไข) | Observed (ผลรันจริง) | PASS/FAIL | หมายเหตุ |
|---|---|---|---|---|---|
| J1 (Transfer) | `IDSS=8 mA, VP=-4 V, VGS=0 V` | `ID = IDSS = 8 mA` | โปรแกรม/ฟังก์ชันคำนวณได้ `ID = 8.0 mA` (และ CLI แสดง `ที่ VGS = 0 V -> ID = 8.000000 mA`) | PASS | ตรงตาม Shockley ที่ VGS=0 |
| J2 (Transfer) | `IDSS=8 mA, VP=-4 V, VGS=VP=-4 V` | ที่ cutoff (`VGS=VP`) ควรได้ `ID = 0 mA` | `ID = 0.0 mA` (CLI แสดง `ที่ VGS = VP -> ID = 0.000000 mA`) | PASS | เข้าใกล้/เท่าศูนย์ตามโมเดล |
| J3 (Transfer) | `IDSS=8 mA, VP=-4 V, VGS=-2 V` | คำนวณมือได้ `ID = 2.0 mA` | `shockley_id(8,-2,-4) = 2.0 mA` | PASS | เทียบ manual กับโปรแกรมตรงกัน |
| J4 (Self-Bias ปกติ) | `VDD=15 V, RD=2 kΩ, RS=1 kΩ, IDSS=8 mA, VP=-4 V` | `VGSQ=-2 V, IDQ=2 mA, VDSQ=9 V`; `VDS >= VGS-VP` ผ่าน; substitution error ใกล้ 0 | `VGSQ=-2.000000 V, IDQ=2.000000 mA, VDSQ=9.000000 V`, status `PASS (อยู่ในช่วงสมมติฐานของโมเดลที่ใช้)`, error(ID)=0.0e+00 mA, error(VGS)=0.0e+00 V | PASS | รากที่เลือกอยู่ในช่วง `-4..0` และผ่าน saturation |
| J5 (Self-Bias Warning) | เปลี่ยนเฉพาะ `VDD=6 V` (ที่เหลือเหมือน J4) | คำนวณจุดตัดได้ `VGSQ=-2 V, IDQ=2 mA` แต่ `VDSQ=0 V < 2 V` จึงไม่ผ่าน saturation -> ต้องมี WARNING (ไม่ใช่ false success) | `VGSQ=-2.000000 V, IDQ=2.000000 mA, VDSQ=0.000000 V`, status `ผ่านการคำนวณ แต่ไม่ผ่านการตรวจเงื่อนไขโมเดล`, warning `VDSQ ไม่ผ่านเงื่อนไข saturation โดยประมาณ ... VDSQ=0.000000 V < 2.000000 V` | PASS | โปรแกรมเตือนถูกต้องตาม design (ทางเลือก C) |
| J6 (Input Validation) | `IDSS=8 mA, VP=0 V` (กรณี VP ไม่ถูกต้องสำหรับ N-channel) | ต้องไม่คำนวณต่อ ต้องแจ้ง `โปรดใส่คำตอบใหม่` และให้กรอกใหม่ | รันจริง: หลังใส่ `VP=0` โปรแกรมแสดง `โปรดใส่คำตอบใหม่` แล้วรับค่าใหม่ (`-4`) และทำงานต่อได้ | PASS | ตรวจ validation ของอินพุตผิด/นอกเงื่อนไขโมเดลอินพุต |

## สรุปผล
- Transfer (J1-J3): PASS ทั้งหมด (ค่าตรงกับ Shockley และตรงกับการคำนวณมือ)
- Self-Bias (J4-J5): PASS ทั้งหมด (J4 ได้ Q-point ถูกต้องและผ่านเงื่อนไข, J5 เตือนเมื่อไม่ผ่าน saturation โดยไม่แสดงว่าเป็นผลสำเร็จหลอก)
- Validation อินพุต (J6): PASS (แสดง `โปรดใส่คำตอบใหม่` และให้ป้อนใหม่)

## หากพบ FAIL (แนวทางแก้)
- ตอนนี้ไม่พบเคส FAIL ในกรณีที่ทดสอบ
- หากอนาคตพบ FAIL ให้บันทึกค่า Observed จริง, ระบุสาเหตุ (เช่น หน่วย, สูตร, เงื่อนไขช่วง, การเลือกราก), แก้โค้ด, แล้วรันซ้ำพร้อมเพิ่มแถวผลรันใหม่ในไฟล์นี้
