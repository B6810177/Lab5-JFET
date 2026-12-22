# Lab 06 — Interactive FET Bias & Q-Point Analyzer

โปรแกรมสำหรับนักศึกษาปริญญาตรีใช้ตรวจคำตอบเรื่อง DC Bias ของ FET (N-channel)  
ครอบคลุม 3 ตระกูล: **JFET**, **d-MOSFET (depletion)** และ **e-MOSFET (enhancement)** พร้อมวงจรไบอัสที่เหมาะกับแต่ละอุปกรณ์

## แบบ Web UI (แนะนำ)
รันคำสั่ง:
```powershell
python lab06_web.py
```
แล้วเปิดเบราว์เซอร์ที่: `http://127.0.0.1:8006`  
(หรือดับเบิลคลิก `run_lab06_web.bat` และอย่าปิดหน้าต่างเซิร์ฟเวอร์ขณะใช้งาน)

### จุดเด่น Web UI
- เลือกแยกตาม **ชนิด FET** (JFET / d-MOSFET / e-MOSFET) แล้วเลือก **วงจรไบอัส** เฉพาะที่เข้ากับอุปกรณ์นั้น (ไม่แสดงรหัส `EE01–EE09` บนหน้าจอ)
- แสดง **แผนผังวงจร DC Bias (SVG)** ของวงจรที่เลือก พร้อมโหนดสำคัญ `G`, `D`, `S`, `VDD`, `GND`
- แสดงเฉพาะพารามิเตอร์ที่เกี่ยวข้องกับวงจรนั้น พร้อมหน่วยชัดเจน (`V`, `mA`, `kOhm`, `mA/V^2`) และคำอธิบายผลต่อสมการ/จุด Q
- ปรับค่าแล้วกดคำนวณหรือกด `Enter` เพื่ออัปเดตผลลัพธ์และกราฟทันที:
  - ค่าจุดทำงาน: `IDQ`, `VGSQ`, `VDSQ`
  - แรงดันโหนด (อ้างอิงกราวด์): `VG`, `VS`, `VD`
  - สมการที่ใช้ + ขั้นตอนแทนค่า + การตรวจเงื่อนไขโมเดล/Operating Status
  - กราฟ **Transfer Curve + Bias Relation** (จุดตัด = Q-point) และ **Drain DC Load Line**
- ตรวจความถูกต้องของอินพุตและเงื่อนไขโมเดล หากไม่ถูกต้องจะแจ้งให้พิมพ์ใหม่และล้างผล/กราฟชุดเดิม (ไม่แสดงคำตอบเดิมเป็นผลใหม่)

## วงจรไบอัสที่รองรับ
| ชนิด FET | วงจรไบอัส |
|---|---|
| **JFET (N-channel)** | Fixed Bias, Self-Bias, Voltage-Divider Bias |
| **d-MOSFET (N-channel)** | Fixed Bias, Self-Bias, Voltage-Divider Bias |
| **e-MOSFET (N-channel)** | Fixed Bias, Voltage-Divider Bias, Drain-to-Gate Feedback Bias (`RG`, `IG ≈ 0`) |

## แบบ Desktop GUI (Tkinter)
```powershell
python lab06_app.py
```
(หรือดับเบิลคลิก `run_lab06.bat`)

## ไฟล์สำคัญ
- `lab06_web.py` — Web UI (แนะนำ)
- `lab06_app.py` — Desktop GUI (Tkinter)
- `run_lab06_web.bat` — ตัวเปิด Web UI บน Windows
- `run_lab06.bat` — ตัวเปิด Desktop GUI บน Windows
- `src/fet_models.py` — สมการ Transfer Characteristic ของ FET (Shockley / Square-law)
- `src/bias_solvers.py` — ตัวแก้ Q-point และตรวจเงื่อนไขโมเดลทุกวงจร
- `docs/design_lab06.md` — รายละเอียดการออกแบบ สมการ และเงื่อนไขการตรวจสอบ
