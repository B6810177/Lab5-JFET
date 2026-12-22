"""
lab06_app.py - Interactive FET Bias & Q-Point Analyzer (Lab 06)
Bright, easy-to-use GUI for undergraduate students.

Run:
    python lab06_app.py
"""

from __future__ import annotations

import math
import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox

# Make src importable
THIS_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(THIS_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from fet_models import jfet_id, dmos_id, emos_id
from bias_solvers import (
    solve_ee01_jfet_fixed, solve_ee02_jfet_self, solve_ee03_jfet_vdiv,
    solve_ee04_dmos_fixed, solve_ee05_dmos_self, solve_ee06_dmos_vdiv,
    solve_ee07_emos_fixed, solve_ee08_emos_vdiv, solve_ee09_emos_feedback,
)


CASES = {
    "EE01 | JFET | Fixed Bias": {
        "id": "EE01", "device": "JFET",
        "fields": ["IDSS_mA", "VP_V", "VDD_V", "RD_kOhm", "VGG_V"],
        "note": "JFET Fixed Bias: กำหนด VGS จาก VGG โดยตรง"
    },
    "EE02 | JFET | Self-Bias": {
        "id": "EE02", "device": "JFET",
        "fields": ["IDSS_mA", "VP_V", "VDD_V", "RD_kOhm", "RS_kOhm"],
        "note": "JFET Self-Bias: VGS = -ID*RS"
    },
    "EE03 | JFET | Voltage-Divider Bias": {
        "id": "EE03", "device": "JFET",
        "fields": ["IDSS_mA", "VP_V", "VDD_V", "RD_kOhm", "RS_kOhm", "R1_kOhm", "R2_kOhm"],
        "note": "JFET Voltage-Divider: VG จาก R1,R2 แล้ว VGS = VG - ID*RS"
    },
    "EE04 | d-MOSFET | Fixed Bias": {
        "id": "EE04", "device": "DMOS",
        "fields": ["IDSS_mA", "VP_V", "VDD_V", "RD_kOhm", "VGG_V"],
        "note": "d-MOSFET Fixed Bias: ศึกษา VGS ลบ/ศูนย์/บวก ได้"
    },
    "EE05 | d-MOSFET | Self-Bias": {
        "id": "EE05", "device": "DMOS",
        "fields": ["IDSS_mA", "VP_V", "VDD_V", "RD_kOhm", "RS_kOhm"],
        "note": "d-MOSFET Self-Bias: VGS = -ID*RS"
    },
    "EE06 | d-MOSFET | Voltage-Divider Bias": {
        "id": "EE06", "device": "DMOS",
        "fields": ["IDSS_mA", "VP_V", "VDD_V", "RD_kOhm", "RS_kOhm", "R1_kOhm", "R2_kOhm"],
        "note": "d-MOSFET Voltage-Divider: VG จาก R1,R2 แล้ว VGS = VG - ID*RS"
    },
    "EE07 | e-MOSFET | Fixed Bias": {
        "id": "EE07", "device": "EMOS",
        "fields": ["k_mA_V2", "VTH_V", "VDD_V", "RD_kOhm", "VGG_V"],
        "note": "e-MOSFET Fixed Bias: VGG ต้องมากกว่า VGS(th) เพื่อให้ MOSFET ติด"
    },
    "EE08 | e-MOSFET | Voltage-Divider Bias": {
        "id": "EE08", "device": "EMOS",
        "fields": ["k_mA_V2", "VTH_V", "VDD_V", "RD_kOhm", "RS_kOhm", "R1_kOhm", "R2_kOhm"],
        "note": "e-MOSFET Voltage-Divider: VG จาก R1,R2 และ VGS = VG - ID*RS"
    },
    "EE09 | e-MOSFET | Feedback Bias (Drain-to-Gate)": {
        "id": "EE09", "device": "EMOS",
        "fields": ["k_mA_V2", "VTH_V", "VDD_V", "RD_kOhm"],
        "note": "e-MOSFET Feedback Bias: VGS = VDS (drain-to-gate feedback)"
    },
}

FIELD_META = {
    "IDSS_mA": ("IDSS (mA)", "8"),
    "VP_V": ("VP / VGS(off) (V)", "-4"),
    "VDD_V": ("VDD (V)", "16"),
    "RD_kOhm": ("RD (kOhm)", "2"),
    "RS_kOhm": ("RS (kOhm)", "1"),
    "R1_kOhm": ("R1 (kOhm)", "1000"),
    "R2_kOhm": ("R2 (kOhm)", "1000"),
    "VGG_V": ("VGG / VGS bias (V)", "-2"),
    "k_mA_V2": ("k (mA/V^2)", "0.5"),
    "VTH_V": ("VGS(th) / VT (V)", "2"),
}


def parse_float(raw: str):
    raw = raw.strip().replace(",", ".")
    if raw == "":
        return None, "ค่าว่าง"
    try:
        val = float(raw)
    except Exception:
        return None, "ไม่ใช่ตัวเลข"
    if not math.isfinite(val):
        return None, "ค่าไม่ถูกต้อง"
    return val, None

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Lab 06 - FET Bias & Q-Point Analyzer (Interactive)")
        self.geometry("1360x820")
        self.minsize(1180, 720)
        self.configure(bg="#f6fbff")
        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except Exception:
            pass
        self.case_var = tk.StringVar(value=list(CASES.keys())[0])
        self.entries = {}
        self.field_widgets = {}
        self.last_result = None
        self._build_ui()
        self._render_fields()
        self._set_defaults_for_case()
        self.compute_and_plot(initial=True)

    def _build_ui(self):
        top = ttk.Frame(self, padding=12)
        top.pack(fill="x")
        tk.Label(top, text="FET Bias & Q-Point Analyzer", bg="#f6fbff", fg="#12507f", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        tk.Label(top, text="เลือกชนิด FET + วงจร (EE01-EE09) ป้อนค่า แล้วกดคำนวณ เพื่อดู Q-point, จุดตัด Transfer-Bias และ Drain DC Load Line", bg="#f6fbff", fg="#3c5f7a", font=("Segoe UI", 10)).pack(anchor="w", pady=(2,0))

        main = tk.Frame(self, bg="#f6fbff", padx=12, pady=12)
        main.pack(fill="both", expand=True)
        left = tk.Frame(main, bg="#f6fbff")
        left.pack(side="left", fill="y", padx=(0, 10))
        right = tk.Frame(main, bg="#f6fbff")
        right.pack(side="right", fill="both", expand=True)

        case_card = tk.Frame(left, bg="#ffffff", bd=1, relief="solid")
        case_card.pack(fill="x", pady=(0, 10))
        tk.Label(case_card, text="1) เลือกเคส (EE01-EE09)", bg="#ffffff", fg="#12507f", font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=10, pady=(10,4))
        self.case_combo = ttk.Combobox(case_card, textvariable=self.case_var, values=list(CASES.keys()), state="readonly", width=46)
        self.case_combo.pack(fill="x", padx=10)
        self.case_combo.bind("<<ComboboxSelected>>", lambda e: self.on_case_change())
        self.note_label = tk.Label(case_card, text="", bg="#ffffff", fg="#3c5f7a", font=("Segoe UI", 9), justify="left", wraplength=360)
        self.note_label.pack(anchor="w", padx=10, pady=(6,10))

        input_card = tk.Frame(left, bg="#ffffff", bd=1, relief="solid")
        input_card.pack(fill="x", pady=(0, 10))
        tk.Label(input_card, text="2) ป้อนค่าพารามิเตอร์ (หน่วยปกติ)", bg="#ffffff", fg="#12507f", font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=10, pady=(10,4))
        self.form_frame = tk.Frame(input_card, bg="#ffffff")
        self.form_frame.pack(fill="x", padx=10, pady=(0, 10))
        btn_row = tk.Frame(input_card, bg="#ffffff")
        btn_row.pack(fill="x", padx=10, pady=(0,10))
        tk.Button(btn_row, text="คำนวณ / อัปเดตกราฟ", command=self.compute_and_plot, bg="#2b7bbb", fg="white", activebackground="#1f669b", activeforeground="white", font=("Segoe UI", 10, "bold"), relief="flat", padx=10, pady=6).pack(side="left")
        tk.Button(btn_row, text="รีเซ็ตค่าเริ่มต้น", command=self._set_defaults_for_case, bg="#e9f3fb", fg="#12507f", relief="flat", padx=10, pady=6, font=("Segoe UI", 10)).pack(side="left", padx=8)
        self.msg_label = tk.Label(input_card, text="", bg="#ffffff", fg="#b23a48", font=("Segoe UI", 9), justify="left", wraplength=360)
        self.msg_label.pack(anchor="w", padx=10, pady=(0,10))

        result_card = tk.Frame(left, bg="#ffffff", bd=1, relief="solid")
        result_card.pack(fill="both", expand=True)
        tk.Label(result_card, text="3) ผลลัพธ์ (ตรวจคำตอบ)", bg="#ffffff", fg="#12507f", font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=10, pady=(10,4))
        self.result_text = tk.Text(result_card, height=20, width=50, wrap="word", bg="#fbfdff", fg="#17324d", relief="flat", font=("Consolas", 9))
        self.result_text.pack(fill="both", expand=True, padx=10, pady=(0,10))

        plot_card = tk.Frame(right, bg="#ffffff", bd=1, relief="solid")
        plot_card.pack(fill="both", expand=True)
        tk.Label(plot_card, text="กราฟ (แสดงทันทีเมื่อคำนวณ) — Transfer/Bias intersection และ Drain DC Load Line", bg="#ffffff", fg="#12507f", font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=10, pady=(8,2))
        self.fig = Figure(figsize=(9.5, 7.2), dpi=100, facecolor="#ffffff")
        self.ax_transfer = self.fig.add_subplot(211)
        self.ax_load = self.fig.add_subplot(212)
        self.fig.subplots_adjust(hspace=0.38, left=0.09, right=0.97, top=0.93, bottom=0.08)
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_card)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=8)

    def _render_fields(self):
        for w in self.form_frame.winfo_children():
            w.destroy()
        self.entries.clear()
        self.field_widgets.clear()
        case = CASES[self.case_var.get()]
        for i, field in enumerate(case["fields"]):
            label, default = FIELD_META[field]
            tk.Label(self.form_frame, text=label, bg="#ffffff", fg="#17324d", font=("Segoe UI", 10)).grid(row=i, column=0, sticky="w", pady=3)
            ent = tk.Entry(self.form_frame, width=16, font=("Segoe UI", 10), bg="#f7fbff", fg="#17324d", relief="solid", bd=1)
            ent.grid(row=i, column=1, sticky="e", pady=3, padx=(10,0))
            ent.insert(0, default)
            self.entries[field] = ent
            self.field_widgets[field] = ent
        self.note_label.config(text=case["note"])

    def _set_defaults_for_case(self):
        case = CASES[self.case_var.get()]
        # set case-specific sensible defaults
        defaults = {f: FIELD_META[f][1] for f in case["fields"]}
        if case["id"] == "EE01":
            defaults.update({"IDSS_mA":"8","VP_V":"-4","VDD_V":"16","RD_kOhm":"2","VGG_V":"-2"})
        elif case["id"] == "EE02":
            defaults.update({"IDSS_mA":"8","VP_V":"-4","VDD_V":"16","RD_kOhm":"2","RS_kOhm":"1"})
        elif case["id"] == "EE03":
            defaults.update({"IDSS_mA":"8","VP_V":"-4","VDD_V":"16","RD_kOhm":"2","RS_kOhm":"1","R1_kOhm":"2000","R2_kOhm":"270"})
        elif case["id"] == "EE04":
            defaults.update({"IDSS_mA":"10","VP_V":"-4","VDD_V":"20","RD_kOhm":"1.5","VGG_V":"0"})
        elif case["id"] == "EE05":
            defaults.update({"IDSS_mA":"10","VP_V":"-4","VDD_V":"20","RD_kOhm":"1.5","RS_kOhm":"0.5"})
        elif case["id"] == "EE06":
            defaults.update({"IDSS_mA":"10","VP_V":"-4","VDD_V":"24","RD_kOhm":"1.5","RS_kOhm":"1","R1_kOhm":"22000","R2_kOhm":"4700"})
        elif case["id"] == "EE07":
            defaults.update({"k_mA_V2":"0.3","VTH_V":"2","VDD_V":"20","RD_kOhm":"2","VGG_V":"4"})
        elif case["id"] == "EE08":
            defaults.update({"k_mA_V2":"0.3","VTH_V":"2","VDD_V":"20","RD_kOhm":"2","RS_kOhm":"1","R1_kOhm":"10000","R2_kOhm":"10000"})
        elif case["id"] == "EE09":
            defaults.update({"k_mA_V2":"0.25","VTH_V":"3","VDD_V":"20","RD_kOhm":"2"})

        for field in case["fields"]:
            ent = self.entries.get(field)
            if not ent:
                continue
            ent.delete(0, tk.END)
            ent.insert(0, defaults.get(field, FIELD_META[field][1]))
        self.msg_label.config(text="ใส่ค่าแล้วกด 'คำนวณ / อัปเดตกราฟ' ได้เลย", fg="#2b6a4a")

    def on_case_change(self):
        self._render_fields()
        self._set_defaults_for_case()
        self.compute_and_plot(initial=True)

    def _get_inputs(self):
        case = CASES[self.case_var.get()]
        values = {}
        for field in case["fields"]:
            ent = self.entries[field]
            raw = ent.get()
            val, err = parse_float(raw)
            if err:
                return None, (field, err)
            values[field] = val
        return values, None

    def _validate(self, case_id, v):
        # Common
        def req_pos(name): 
            return None if v[name] > 0 else f"{name} ต้องมากกว่า 0"
        def req_nonneg(name):
            return None if v[name] >= 0 else f"{name} ต้องไม่ติดลบ"
        def req_neg(name):
            return None if v[name] < 0 else f"{name} ต้องเป็นค่าลบ (N-channel)"

        if case_id in ("EE01","EE02","EE03","EE04","EE05","EE06"):
            for k,msg in [("IDSS_mA", req_pos("IDSS_mA")), ("VP_V", req_neg("VP_V")), ("VDD_V", req_pos("VDD_V")), ("RD_kOhm", req_pos("RD_kOhm"))]:
                if msg: return msg
            if case_id in ("EE02","EE05"):
                if v["RS_kOhm"] <= 0: return "RS_kOhm ต้องมากกว่า 0"
            if case_id in ("EE03","EE06"):
                if v["RS_kOhm"] <= 0: return "RS_kOhm ต้องมากกว่า 0"
                if v["R1_kOhm"] <= 0: return "R1_kOhm ต้องมากกว่า 0"
                if v["R2_kOhm"] <= 0: return "R2_kOhm ต้องมากกว่า 0"
            # VGG can be 0/neg/pos depending case; for JFET fixed usually <=0 but allow and warn via solver
        else:
            for k in ("k_mA_V2","VTH_V","VDD_V","RD_kOhm"):
                msg = req_pos(k)
                if msg: return msg
            if case_id == "EE08":
                if v["RS_kOhm"] < 0: return "RS_kOhm ต้องไม่ติดลบ"
                if v["R1_kOhm"] <= 0: return "R1_kOhm ต้องมากกว่า 0"
                if v["R2_kOhm"] <= 0: return "R2_kOhm ต้องมากกว่า 0"
        return None

    def compute_and_plot(self, initial=False):
        case = CASES[self.case_var.get()]
        case_id = case["id"]
        values, err = self._get_inputs()
        if err:
            field, reason = err
            label = FIELD_META[field][0]
            self.msg_label.config(text=f"ข้อมูลไม่ถูกต้อง: {label} ({reason}) กรุณาพิมพ์ใหม่ให้ถูกต้อง", fg="#b23a48")
            if not initial:
                messagebox.showwarning("ข้อมูลไม่ถูกต้อง", f"{label}\n{reason}\n\nกรุณาพิมพ์ค่าใหม่ให้ถูกต้อง")
            try:
                self.entries[field].focus_set()
                self.entries[field].select_range(0, tk.END)
            except Exception:
                pass
            return

        vmsg = self._validate(case_id, values)
        if vmsg:
            self.msg_label.config(text=f"ข้อมูลไม่เหมาะสม: {vmsg} กรุณาพิมพ์ใหม่", fg="#b23a48")
            if not initial:
                messagebox.showwarning("ข้อมูลไม่เหมาะสม", vmsg + "\n\nกรุณาพิมพ์ค่าใหม่")
            return

        try:
            res = self._solve_case(case_id, values)
        except Exception as e:
            self.msg_label.config(text=f"เกิดข้อผิดพลาดในการคำนวณ: {e}", fg="#b23a48")
            if not initial:
                messagebox.showerror("คำนวณไม่ได้", str(e))
            return

        self.last_result = res
        self._render_result(res, values)
        self._plot_result(res, values)
        self.msg_label.config(text="คำนวณและอัปเดตกราฟแล้ว (ปรับค่าแล้วกดคำนวณใหม่เพื่อดูการเปลี่ยนของ Q-point)", fg="#2b6a4a")

    def _solve_case(self, case_id, v):
        if case_id == "EE01":
            return solve_ee01_jfet_fixed(v["IDSS_mA"], v["VP_V"], v["VDD_V"], v["RD_kOhm"], v["VGG_V"])
        if case_id == "EE02":
            return solve_ee02_jfet_self(v["IDSS_mA"], v["VP_V"], v["VDD_V"], v["RD_kOhm"], v["RS_kOhm"])
        if case_id == "EE03":
            return solve_ee03_jfet_vdiv(v["IDSS_mA"], v["VP_V"], v["VDD_V"], v["RD_kOhm"], v["RS_kOhm"], v["R1_kOhm"], v["R2_kOhm"])
        if case_id == "EE04":
            return solve_ee04_dmos_fixed(v["IDSS_mA"], v["VP_V"], v["VDD_V"], v["RD_kOhm"], v["VGG_V"])
        if case_id == "EE05":
            return solve_ee05_dmos_self(v["IDSS_mA"], v["VP_V"], v["VDD_V"], v["RD_kOhm"], v["RS_kOhm"])
        if case_id == "EE06":
            return solve_ee06_dmos_vdiv(v["IDSS_mA"], v["VP_V"], v["VDD_V"], v["RD_kOhm"], v["RS_kOhm"], v["R1_kOhm"], v["R2_kOhm"])
        if case_id == "EE07":
            return solve_ee07_emos_fixed(v["k_mA_V2"], v["VTH_V"], v["VDD_V"], v["RD_kOhm"], v["VGG_V"])
        if case_id == "EE08":
            return solve_ee08_emos_vdiv(v["k_mA_V2"], v["VTH_V"], v["VDD_V"], v["RD_kOhm"], v["RS_kOhm"], v["R1_kOhm"], v["R2_kOhm"])
        if case_id == "EE09":
            return solve_ee09_emos_feedback(v["k_mA_V2"], v["VTH_V"], v["VDD_V"], v["RD_kOhm"])
        raise ValueError(f"Unknown case {case_id}")

    def _render_result(self, res, values):
        self.result_text.delete("1.0", tk.END)
        lines = []
        lines.append(f"เคส: {res.case_id}  ({res.device})")
        lines.append("")
        lines.append("สมการที่ใช้:")
        for eq in res.equations:
            lines.append(f"- {eq}")
        lines.append("")
        if math.isfinite(res.vgsq_v) and math.isfinite(res.idq_ma) and math.isfinite(res.vdsq_v):
            lines.append("ผลลัพธ์ Q-point:")
            lines.append(f"  VGSQ = {res.vgsq_v:.6f} V")
            lines.append(f"  IDQ  = {res.idq_ma:.6f} mA")
            lines.append(f"  VDSQ = {res.vdsq_v:.6f} V")
        else:
            lines.append("ผลลัพธ์ Q-point: ไม่สามารถหาค่าได้")

        lines.append("")
        lines.append("การตรวจสอบ:")
        c = res.checks or {}
        if "VG_V" in c:
            lines.append(f"  VG = {c['VG_V']:.6f} V")
        if "id_from_transfer_mA" in c:
            lines.append(f"  ID(transfer @VGSQ) = {c['id_from_transfer_mA']:.9f} mA")
        if "id_from_bias_mA" in c:
            lines.append(f"  ID(bias relation)  = {c['id_from_bias_mA']:.9f} mA")
        if "error_mA" in c:
            lines.append(f"  error(ID) = {c['error_mA']:.3e} mA")
        if "saturation_limit_v" in c:
            lines.append(f"  เกณฑ์ saturation โดยประมาณ: VDS >= {c['saturation_limit_v']:.6f} V")

        lines.append("")
        lines.append(f"สถานะ: {res.status if res.status else '-'}")
        if res.warnings:
            lines.append("คำเตือน:")
            for w in res.warnings:
                lines.append(f"  - {w}")
        else:
            lines.append("คำเตือน: ไม่มี (อยู่ในเงื่อนไขที่ตรวจสอบ)")

        lines.append("")
        lines.append("หมายเหตุการเรียนรู้:")
        lines.append("- จุด Q คือจุดตัดของ Device Transfer กับ Bias Relation")
        lines.append("- Q เดียวกันต้องสอดคล้องกับ Drain DC Load Line: VDS = VDD - ID*(RD+RS)")
        lines.append("- ถ้าสถานะไม่ผ่านเงื่อนไขโมเดล ให้ตีความผลอย่างระมัดระวัง")
        self.result_text.insert("1.0", "\n".join(lines))

    def _plot_result(self, res, values):
        self.ax_transfer.clear()
        self.ax_load.clear()
        case = CASES[self.case_var.get()]
        case_id = case["id"]

        # Determine transfer curve range
        if case["device"] in ("JFET", "DMOS"):
            vp = values["VP_V"]
            vmin = min(vp - 0.5, -abs(vp) - 1)
            vmax = 0.8
            if case["device"] == "DMOS":
                vmax = max(2.0, abs(vp) + 0.5, (res.vgsq_v if math.isfinite(res.vgsq_v) else 0) + 0.5)
                vmin = min(vp - 0.5, (res.vgsq_v if math.isfinite(res.vgsq_v) else vp) - 0.5)
            xs = [vmin + (vmax - vmin) * i / 399 for i in range(400)]
            if case["device"] == "JFET":
                ys = [jfet_id(values["IDSS_mA"], values["VP_V"], x) for x in xs]
            else:
                ys = [dmos_id(values["IDSS_mA"], values["VP_V"], x) for x in xs]
            x_label = "VGS (V)"
        else:
            vth = values["VTH_V"]
            vmax = max(vth + 6, (res.vgsq_v if math.isfinite(res.vgsq_v) else vth) + 2, values.get("VDD_V", 10))
            vmin = min(0, vth - 1)
            xs = [vmin + (vmax - vmin) * i / 399 for i in range(400)]
            ys = [emos_id(values["k_mA_V2"], values["VTH_V"], x) for x in xs]
            x_label = "VGS (V)"

        # Transfer plot
        self.ax_transfer.plot(xs, ys, color="#1f77b4", linewidth=2.2, label="Device Transfer Curve")
        if res.bias_line_vgs and res.bias_line_id:
            # clip for display
            bx, by = res.bias_line_vgs, res.bias_line_id
            # only plot within y range
            y_max = max(max(ys) * 1.2, (res.idq_ma if math.isfinite(res.idq_ma) else 0) * 1.5, 1.0)
            bx2, by2 = [], []
            for xv, yv in zip(bx, by):
                if -y_max*0.2 <= yv <= y_max*1.2 and vmin - 1 <= xv <= vmax + 1:
                    bx2.append(xv); by2.append(yv)
            if len(bx2) >= 2:
                self.ax_transfer.plot(bx2, by2, color="#e67e22", linewidth=2.0, linestyle="--", label="Bias Relation")

        if math.isfinite(res.vgsq_v) and math.isfinite(res.idq_ma):
            self.ax_transfer.scatter([res.vgsq_v], [res.idq_ma], color="#d62728", s=60, zorder=5, label="Q-point")
            self.ax_transfer.annotate(f"Q\nVGSQ={res.vgsq_v:.3f} V\nIDQ={res.idq_ma:.3f} mA",
                                      xy=(res.vgsq_v, res.idq_ma),
                                      xytext=(10, 10), textcoords="offset points",
                                      bbox=dict(boxstyle="round,pad=0.3", fc="#fff9db", ec="#d6a400", alpha=0.95),
                                      fontsize=8, color="#7a4a00")
        self.ax_transfer.set_title("Transfer Characteristic + Bias Relation (จุดตัด = Q-point)", fontsize=10, color="#12507f")
        self.ax_transfer.set_xlabel(x_label)
        self.ax_transfer.set_ylabel("ID (mA)")
        self.ax_transfer.grid(True, alpha=0.25)
        self.ax_transfer.legend(fontsize=8, loc="best")
        self.ax_transfer.set_facecolor("#fcfeff")

        # Load line plot
        if res.load_line_vds and res.load_line_id:
            self.ax_load.plot(res.load_line_vds, res.load_line_id, color="#2ca02c", linewidth=2.2, label="Drain DC Load Line")
        if math.isfinite(res.vdsq_v) and math.isfinite(res.idq_ma):
            self.ax_load.scatter([res.vdsq_v], [res.idq_ma], color="#d62728", s=60, zorder=5, label="Q-point")
            self.ax_load.annotate(f"Q\nVDSQ={res.vdsq_v:.3f} V\nIDQ={res.idq_ma:.3f} mA",
                                  xy=(res.vdsq_v, res.idq_ma), xytext=(10,10), textcoords="offset points",
                                  bbox=dict(boxstyle="round,pad=0.3", fc="#fff9db", ec="#d6a400", alpha=0.95),
                                  fontsize=8, color="#7a4a00")
        # draw VDD marker
        vdd = values.get("VDD_V")
        if vdd is not None and math.isfinite(vdd):
            self.ax_load.axvline(vdd, color="#999999", linestyle=":", linewidth=1, alpha=0.6)
            self.ax_load.text(vdd, 0, " VDD", color="#666666", fontsize=8, va="bottom")
        self.ax_load.set_title("Drain DC Load Line และตำแหน่ง Q-point", fontsize=10, color="#12507f")
        self.ax_load.set_xlabel("VDS (V)")
        self.ax_load.set_ylabel("ID (mA)")
        self.ax_load.grid(True, alpha=0.25)
        self.ax_load.legend(fontsize=8, loc="best")
        self.ax_load.set_facecolor("#fcfeff")
        # reasonable limits
        if res.load_line_vds:
            xmax = max(max(res.load_line_vds) * 1.05, (res.vdsq_v if math.isfinite(res.vdsq_v) else 0) * 1.2, 1)
            ymax = max(max(res.load_line_id) * 1.2, (res.idq_ma if math.isfinite(res.idq_ma) else 0) * 1.4, 1)
            self.ax_load.set_xlim(left=min(0, -xmax*0.02), right=xmax)
            self.ax_load.set_ylim(bottom=min(0, -ymax*0.05), top=ymax)

        self.canvas.draw_idle()


if __name__ == "__main__":
    app = App()
    app.mainloop()
