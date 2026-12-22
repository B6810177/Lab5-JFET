# Lab 06 Design — Interactive FET Bias & Q-Point Analyzer

## เป้าหมาย
โปรแกรมสำหรับนักศึกษาปริญญาตรี ใช้ตรวจคำตอบการวิเคราะห์ DC Bias ของ FET โดยครอบคลุม 3 ตระกูล (JFET, d-MOSFET, e-MOSFET) และ 4 รูปแบบวงจรไบอัส (Fixed / Self / Voltage-Divider / Feedback) ตามความเหมาะสมของแต่ละอุปกรณ์
สไตล์หน้าจอ: โทนสว่าง อ่านง่าย หน่วยปกติ (V, mA, kOhm) แสดงกราฟทันที

## ขอบเขต (EE01-EE09)
| รหัส | FET | Bias Circuit | สมการ Bias Relation (หลัก) | หมายเหตุ |
|---|---|---|---|---|
| EE01 | JFET (n-ch) | Fixed Bias | `VGS = VGG` (กำหนดจากแหล่ง bias gate), `VDS = VDD - ID*RD` | VGS ต้องเหมาะสม (โดยทั่วไปเป็นลบ/0) |
| EE02 | JFET (n-ch) | Self-Bias | `VGS = -ID*RS` (VG≈0), `VDS = VDD - ID*(RD+RS)` | RS สร้าง feedback |
| EE03 | JFET (n-ch) | Voltage-Divider Bias | `VG = VDD*R2/(R1+R2)`, `VGS = VG - ID*RS`, `VDS = VDD - ID*(RD+RS)` | ต้องคำนึงถึง RS |
| EE04 | d-MOSFET (n-ch) | Fixed Bias | `VGS = VGG`, `VDS = VDD - ID*RD` | รองรับ VGS ลบ/0/บวก (depletion mode) |
| EE05 | d-MOSFET (n-ch) | Self-Bias | `VGS = -ID*RS`, `VDS = VDD - ID*(RD+RS)` | เหมือน JFET self-bias แต่ device อนุญาต VGS>0 ได้ |
| EE06 | d-MOSFET (n-ch) | Voltage-Divider Bias | `VG = VDD*R2/(R1+R2)`, `VGS = VG - ID*RS`, `VDS = VDD - ID*(RD+RS)` | ได้ Q ได้ทั้ง VGS บวก/ลบตามพารามิเตอร์ |
| EE07 | e-MOSFET (n-ch) | Fixed Bias | `VGS = VGG`, `VDS = VDD - ID*RD` | ต้อง `VGS > VGS(th)` ถึงจะมี ID > 0 |
| EE08 | e-MOSFET (n-ch) | Voltage-Divider Bias | `VG = VDD*R2/(R1+R2)`, `VGS = VG - ID*RS` (ถ้าไม่มี RS จะ `VGS=VG`), `VDS = VDD - ID*(RD+RS)` | VG ต้องมากพอเทียบ VT |
| EE09 | e-MOSFET (n-ch) | Feedback Bias (Drain-to-Gate) | `VGS = VDS` (IG≈0, RG ใหญ่), `VDS = VDD - ID*RD` | จุดตัดกับ transfer ของ e-MOSFET |

## สมการ Transfer (Device)
- JFET / d-MOSFET (Shockley): `ID = IDSS * (1 - VGS/VP)^2` (ใช้ช่วงโมเดลเหมาะสม; JFET โดยทั่วไป `VP<=VGS<=0`, d-MOSFET ขยายได้ถึง `VGS>0` จนถึงขอบเขตที่โมเดล/พารามิเตอร์สมเหตุสมผล)
- e-MOSFET: `ID = k * (VGS - VGS(th))^2` สำหรับ `VGS >= VGS(th)` มิฉะนั้น `ID=0` (cutoff)

## Drain DC Load Line
จาก KVL ฝั่ง drain-source:
`VDS = VDD - ID*(RD + RS_effective)`  =>  `ID = (VDD - VDS) / (RD + RS_effective)`
จุดบน load line: `(VDS=VDD, ID=0)` และ `(VDS=0, ID=VDD/(RD+RS))`
Q-point ต้องอยู่บน load line นี้ด้วย: `VDSQ = VDD - IDQ*(RD+RS)`

## การแสดงผล (Interactive)
- เลือกชนิด FET + วงจรไบอัส (เฉพาะ combination ที่รองรับ EE01-EE09)
- กรอกพารามิเตอร์ (หน่วยปกติ) แล้วกดคำนวณ/ปรับค่า
- แสดงกราฟ 2 ส่วน:
  1. **Transfer + Bias relation** (แกน VGS-ID) พร้อมจุดตัด Q
  2. **Drain DC Load Line** (แกน VDS-ID) พร้อม Q-point และบริเวณ operating region
- แสดงค่าผลลัพธ์ `IDQ, VGSQ, VDSQ` + สมการที่ใช้ + เงื่อนไขโมเดล + warning เมื่อไม่ผ่าน
- ถ้าข้อมูลผิด/ไม่ครบ/นอกช่วง: แจ้งให้พิมพ์ใหม่ (ไม่คำนวณผลหลอก)

## Validation / Model Conditions
- ตรวจ input เป็นตัวเลขและอยู่ในช่วงสมเหตุสมผล
- JFET: `IDSS>0, VP<0`; ตรวจ `VP<=VGSQ<=0` (และเตือนถ้าอยู่นอก saturation โดยประมาณ)
- d-MOSFET: `IDSS>0, VP<0`; อนุญาต VGS>0 ได้ แต่เตือนเมื่ออยู่นอกช่วงที่ควรพิจารณา
- e-MOSFET: `VGS(th)>0, k>0`; ต้อง `VGSQ>=VGS(th)` สำหรับ conduction
- Saturation checks (โดยประมาณ):
  - JFET/d-MOSFET: `VDS >= VGS - VP`
  - e-MOSFET: `VDS >= VGS - VGS(th)`
- ถ้าหา root ไม่ได้/ไม่เป็น physical root: แสดงข้อความชัดเจนและไม่รายงานว่าเป็น Q-point ที่ถูกต้อง

## สถาปัตยกรรม (ง่าย/ขยายได้)
- `src/fet_models.py` — transfer equations per device
- `src/bias_solvers.py` — bias relation + solve Q-point per EE case
- `src/plotting.py` — วาดกราฟ transfer intersection + load line
- `lab06_app.py` — GUI (tkinter + matplotlib embed) โทนสว่าง interactive
- `main.py` (เดิม) — คงไว้สำหรับ Lab 5

## วิธีรัน (เป้าหมาย)
```powershell
python lab06_app.py
```
