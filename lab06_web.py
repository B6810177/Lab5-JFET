"""
lab06_web.py - Lab 06 Interactive FET Bias & Q-Point Analyzer (Web UI)

Run:
    python lab06_web.py
Then open: http://127.0.0.1:8006
"""

from __future__ import annotations

import json
import math
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(THIS_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from fet_models import jfet_id, dmos_id, emos_id  # noqa: E402
from bias_solvers import (  # noqa: E402
    solve_ee01_jfet_fixed, solve_ee02_jfet_self, solve_ee03_jfet_vdiv,
    solve_ee04_dmos_fixed, solve_ee05_dmos_self, solve_ee06_dmos_vdiv,
    solve_ee07_emos_fixed, solve_ee08_emos_vdiv, solve_ee09_emos_feedback,
)

HOST = "127.0.0.1"
PORT = 8006


DEVICE_BIAS_OPTIONS = {
    "JFET": [
        {"id":"fixed", "label":"Fixed Bias (Gate bias voltage / VGG)", "solver":"EE01"},
        {"id":"self", "label":"Self-Bias (RS)", "solver":"EE02"},
        {"id":"vdiv", "label":"Voltage-Divider Bias (R1,R2,RS)", "solver":"EE03"},
    ],
    "DMOS": [
        {"id":"fixed", "label":"Fixed Bias (Gate bias voltage / VGG)", "solver":"EE04"},
        {"id":"self", "label":"Self-Bias (RS)", "solver":"EE05"},
        {"id":"vdiv", "label":"Voltage-Divider Bias (R1,R2,RS)", "solver":"EE06"},
    ],
    "EMOS": [
        {"id":"fixed", "label":"Fixed Bias (Gate bias voltage / VGG)", "solver":"EE07"},
        {"id":"vdiv", "label":"Voltage-Divider Bias (R1,R2,RS)", "solver":"EE08"},
        {"id":"feedback", "label":"Drain-to-Gate Feedback Bias (RG, IG≈0)", "solver":"EE09"},
    ],
}

# Internal case definitions (solver mapping) - not shown as EE codes in UI
CASES = {
    "EE01": {"label": "JFET Fixed Bias", "device": "JFET", "bias":"Fixed Bias", "fields": ["IDSS_mA","VP_V","VDD_V","RD_kOhm","VGG_V"]},
    "EE02": {"label": "JFET Self-Bias", "device": "JFET", "bias":"Self-Bias", "fields": ["IDSS_mA","VP_V","VDD_V","RD_kOhm","RS_kOhm"]},
    "EE03": {"label": "JFET Voltage-Divider Bias", "device": "JFET", "bias":"Voltage-Divider Bias", "fields": ["IDSS_mA","VP_V","VDD_V","RD_kOhm","RS_kOhm","R1_kOhm","R2_kOhm"]},
    "EE04": {"label": "d-MOSFET Fixed Bias", "device": "DMOS", "bias":"Fixed Bias", "fields": ["IDSS_mA","VP_V","VDD_V","RD_kOhm","VGG_V"]},
    "EE05": {"label": "d-MOSFET Self-Bias", "device": "DMOS", "bias":"Self-Bias", "fields": ["IDSS_mA","VP_V","VDD_V","RD_kOhm","RS_kOhm"]},
    "EE06": {"label": "d-MOSFET Voltage-Divider Bias", "device": "DMOS", "bias":"Voltage-Divider Bias", "fields": ["IDSS_mA","VP_V","VDD_V","RD_kOhm","RS_kOhm","R1_kOhm","R2_kOhm"]},
    "EE07": {"label": "e-MOSFET Fixed Bias", "device": "EMOS", "bias":"Fixed Bias", "fields": ["k_mA_V2","VTH_V","VDD_V","RD_kOhm","VGG_V"]},
    "EE08": {"label": "e-MOSFET Voltage-Divider Bias", "device": "EMOS", "bias":"Voltage-Divider Bias", "fields": ["k_mA_V2","VTH_V","VDD_V","RD_kOhm","RS_kOhm","R1_kOhm","R2_kOhm"]},
    "EE09": {"label": "e-MOSFET Drain-to-Gate Feedback Bias", "device": "EMOS", "bias":"Drain-to-Gate Feedback Bias", "fields": ["k_mA_V2","VTH_V","VDD_V","RD_kOhm"]},
}

FIELD_META = {
    "IDSS_mA": {"label": "IDSS", "unit": "mA", "default": 8, "hint": "กระแสเดรนเมื่อ VGS=0 (Shockley). ใช้กับ JFET/d-MOSFET", "affects":"กำหนด transfer curve และ IDQ"},
    "VP_V":    {"label": "VP = VGS(off)", "unit": "V", "default": -4, "hint": "ค่า pinch-off ของ N-channel ต้องเป็นค่าลบ (เช่น -4 V). ไม่ใช่ VGS(th) ของ e-MOSFET", "affects":"กำหนดช่วง cutoff/saturation และ transfer curve"},
    "VDD_V":   {"label": "VDD (DC supply)", "unit": "V", "default": 16, "hint": "แรงดันเลี้ยง DC บวก อ้างอิงกราวด์ (GND = 0 V)", "affects":"กำหนด VG (divider) และ Drain DC Load Line"},
    "RD_kOhm": {"label": "RD", "unit": "kOhm", "default": 2, "hint": "ตัวต้านทานที่ drain (kOhm)", "affects":"มีผลต่อ VD, VDS และ load line: VDS = VDD - ID*(RD+RS)"},
    "RS_kOhm": {"label": "RS", "unit": "kOhm", "default": 1, "hint": "ตัวต้านทานที่ source (kOhm)", "affects":"มีผลต่อ VS และ VGS: VGS = VG - ID*RS (self-bias/voltage-divider)"},
    "R1_kOhm": {"label": "R1 (divider บน)", "unit": "kOhm", "default": 1000, "hint": "ตัวแบ่งแรงดัน gate ด้านบนต่อ VDD", "affects":"กำหนด VG = VDD*R2/(R1+R2)"},
    "R2_kOhm": {"label": "R2 (divider ล่าง)", "unit": "kOhm", "default": 1000, "hint": "ตัวแบ่งแรงดัน gate ด้านล่างลงกราวด์", "affects":"กำหนด VG = VDD*R2/(R1+R2)"},
    "VGG_V":   {"label": "VGG / VG (Gate Bias Voltage)", "unit": "V", "default": -2, "hint": "แรงดันไบอัส gate โดยตรง (อ้างอิงกราวด์). สำหรับ Fixed Bias: VGS = VGG (เมื่อ source ลงกราวด์)", "affects":"กำหนด VGS โดยตรงใน Fixed Bias"},
    "k_mA_V2": {"label": "k", "unit": "mA/V^2", "default": 0.3, "hint": "ค่าคงที่อุปกรณ์ e-MOSFET (หน่วย mA/V^2) ในสมการ ID = k(VGS-VTH)^2", "affects":"กำหนดความชัน transfer curve และ IDQ"},
    "VTH_V":   {"label": "VGS(th) = VT", "unit": "V", "default": 2, "hint": "แรงดันขีดเริ่มของ e-MOSFET (N-channel > 0). ถ้า VGS <= VTH จะ cutoff", "affects":"กำหนดเงื่อนไขเปิดอุปกรณ์และช่วง saturation"},
    "RG_kOhm": {"label": "RG (reference)", "unit": "kOhm", "default": 1000, "hint": "ตัวต้านทาน gate (DC ideal: IG≈0). ในวงจร feedback นี้ RG ไม่เปลี่ยนสมการ DC Q-point แต่มีผลจริงเรื่อง leakage/noise/bias stability", "affects":"DC ideal: ไม่เปลี่ยน Q-point (IG≈0)"},
}

CASE_DEFAULTS = {
    "EE01": {"IDSS_mA":8,"VP_V":-4,"VDD_V":16,"RD_kOhm":2,"VGG_V":-2},
    "EE02": {"IDSS_mA":8,"VP_V":-4,"VDD_V":16,"RD_kOhm":2,"RS_kOhm":1},
    "EE03": {"IDSS_mA":8,"VP_V":-4,"VDD_V":16,"RD_kOhm":2,"RS_kOhm":1,"R1_kOhm":2000,"R2_kOhm":270},
    "EE04": {"IDSS_mA":10,"VP_V":-4,"VDD_V":20,"RD_kOhm":1.5,"VGG_V":0},
    "EE05": {"IDSS_mA":10,"VP_V":-4,"VDD_V":20,"RD_kOhm":1.5,"RS_kOhm":0.5},
    "EE06": {"IDSS_mA":10,"VP_V":-4,"VDD_V":24,"RD_kOhm":1.5,"RS_kOhm":1,"R1_kOhm":22000,"R2_kOhm":4700},
    "EE07": {"k_mA_V2":0.3,"VTH_V":2,"VDD_V":20,"RD_kOhm":2,"VGG_V":4},
    "EE08": {"k_mA_V2":0.3,"VTH_V":2,"VDD_V":20,"RD_kOhm":2,"RS_kOhm":1,"R1_kOhm":10000,"R2_kOhm":10000},
    "EE09": {"k_mA_V2":0.25,"VTH_V":3,"VDD_V":20,"RD_kOhm":2,"RG_kOhm":1000},
}

def _num(v):
    try:
        x = float(v)
        if not math.isfinite(x):
            return None
        return x
    except Exception:
        return None


def validate_inputs(case_id: str, inputs: dict):
    case = CASES[case_id]
    clean = {}
    for f in case["fields"]:
        if f not in inputs:
            return None, f"กรุณากรอกค่า {FIELD_META[f]['label']}"
        val = _num(inputs[f])
        if val is None:
            return None, f"{FIELD_META[f]['label']} ต้องเป็นตัวเลข (กรุณาพิมพ์ใหม่)"
        clean[f] = val

    # physical/basic checks
    if case["device"] in ("JFET", "DMOS"):
        if clean["IDSS_mA"] <= 0: return None, "IDSS ต้องมากกว่า 0 mA (กรุณาพิมพ์ใหม่)"
        if clean["VP_V"] >= 0: return None, "VP (VGS(off)) ต้องเป็นค่าลบสำหรับ N-channel (กรุณาพิมพ์ใหม่)"
    else:
        if clean["k_mA_V2"] <= 0: return None, "k ต้องมากกว่า 0 mA/V^2 (กรุณาพิมพ์ใหม่)"
        if clean["VTH_V"] <= 0: return None, "VGS(th) ต้องมากกว่า 0 V (กรุณาพิมพ์ใหม่)"

    if clean["VDD_V"] <= 0: return None, "VDD ต้องมากกว่า 0 V (กรุณาพิมพ์ใหม่)"
    if clean["RD_kOhm"] <= 0: return None, "RD ต้องมากกว่า 0 kOhm (กรุณาพิมพ์ใหม่)"
    if "RS_kOhm" in clean and clean["RS_kOhm"] < 0: return None, "RS ต้องไม่ติดลบ (กรุณาพิมพ์ใหม่)"
    # RS required >0 for these cases (EE08 ใน UI นี้มี RS เป็นพารามิเตอร์ของวงจร)
    if case_id in ("EE02","EE03","EE05","EE06","EE08") and clean.get("RS_kOhm", 0) <= 0:
        return None, "RS ต้องมากกว่า 0 kOhm สำหรับวงจรนี้ (กรุณาพิมพ์ใหม่)"
    if "R1_kOhm" in clean and clean["R1_kOhm"] <= 0: return None, "R1 ต้องมากกว่า 0 kOhm (กรุณาพิมพ์ใหม่)"
    if "R2_kOhm" in clean and clean["R2_kOhm"] <= 0: return None, "R2 ต้องมากกว่า 0 kOhm (กรุณาพิมพ์ใหม่)"

    # Validate optional RG_kOhm if provided (e.g. e-MOSFET Drain-to-Gate Feedback Bias)
    if "RG_kOhm" in inputs and str(inputs["RG_kOhm"]).strip() != "":
        rg_val = _num(inputs["RG_kOhm"])
        if rg_val is None:
            return None, "RG ต้องเป็นตัวเลข (กรุณาพิมพ์ใหม่)"
        if rg_val <= 0:
            return None, "RG ต้องมากกว่า 0 kOhm (กรุณาพิมพ์ใหม่)"
        clean["RG_kOhm"] = rg_val

    # JFET fixed bias: VGG should not be positive? allow but warn in solver; but must be numeric
    return clean, None


def solve_case(case_id: str, v: dict):
    if case_id == "EE01": return solve_ee01_jfet_fixed(v["IDSS_mA"], v["VP_V"], v["VDD_V"], v["RD_kOhm"], v["VGG_V"])
    if case_id == "EE02": return solve_ee02_jfet_self(v["IDSS_mA"], v["VP_V"], v["VDD_V"], v["RD_kOhm"], v["RS_kOhm"])
    if case_id == "EE03": return solve_ee03_jfet_vdiv(v["IDSS_mA"], v["VP_V"], v["VDD_V"], v["RD_kOhm"], v["RS_kOhm"], v["R1_kOhm"], v["R2_kOhm"])
    if case_id == "EE04": return solve_ee04_dmos_fixed(v["IDSS_mA"], v["VP_V"], v["VDD_V"], v["RD_kOhm"], v["VGG_V"])
    if case_id == "EE05": return solve_ee05_dmos_self(v["IDSS_mA"], v["VP_V"], v["VDD_V"], v["RD_kOhm"], v["RS_kOhm"])
    if case_id == "EE06": return solve_ee06_dmos_vdiv(v["IDSS_mA"], v["VP_V"], v["VDD_V"], v["RD_kOhm"], v["RS_kOhm"], v["R1_kOhm"], v["R2_kOhm"])
    if case_id == "EE07": return solve_ee07_emos_fixed(v["k_mA_V2"], v["VTH_V"], v["VDD_V"], v["RD_kOhm"], v["VGG_V"])
    if case_id == "EE08": return solve_ee08_emos_vdiv(v["k_mA_V2"], v["VTH_V"], v["VDD_V"], v["RD_kOhm"], v["RS_kOhm"], v["R1_kOhm"], v["R2_kOhm"])
    if case_id == "EE09": return solve_ee09_emos_feedback(v["k_mA_V2"], v["VTH_V"], v["VDD_V"], v["RD_kOhm"])
    raise ValueError("Unknown case")
def fig_to_svg(fig):
    import io
    import matplotlib.pyplot as plt
    buf = io.BytesIO()
    fig.savefig(buf, format='svg', bbox_inches='tight')
    plt.close(fig)
    data = buf.getvalue().decode('utf-8')
    if data.startswith('<?xml'):
        data = data.split('?>', 1)[1].strip()
    if data.lower().startswith('<!doctype'):
        # remove doctype line
        idx = data.find('>')
        if idx != -1:
            data = data[idx+1:].strip()
    return data


def make_transfer_points(case_device, v, vgsq):
    if case_device in ('JFET', 'DMOS'):
        vp = v['VP_V']
        vmin = min(vp - 0.5, (vgsq - 1.0) if math.isfinite(vgsq) else vp - 0.5)
        if case_device == 'JFET':
            vmax = 0.8
        else:
            vmax = max(2.0, abs(vp) + 0.5, (vgsq + 1.0) if math.isfinite(vgsq) else abs(vp) + 0.5)
        xs = [vmin + (vmax - vmin) * i / 399 for i in range(400)]
        if case_device == 'JFET':
            ys = [jfet_id(v['IDSS_mA'], vp, x) for x in xs]
        else:
            ys = [dmos_id(v['IDSS_mA'], vp, x) for x in xs]
    else:
        vth = v['VTH_V']
        vdd = v.get('VDD_V', vth + 10)
        vmin = min(0.0, vth - 1.0)
        vmax = max(vdd, vth + 6.0, (vgsq + 2.0) if math.isfinite(vgsq) else vth + 6.0)
        xs = [vmin + (vmax - vmin) * i / 399 for i in range(400)]
        ys = [emos_id(v['k_mA_V2'], vth, x) for x in xs]
    return xs, ys


def build_plots_svg(res, case_device, values):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    xs, ys = make_transfer_points(case_device, values, res.vgsq_v)

    # Transfer plot
    fig, ax = plt.subplots(figsize=(6.6, 3.9), facecolor='white')
    ax.plot(xs, ys, color='#1f77b4', linewidth=2.2, label='Device Transfer Curve')
    if res.bias_line_vgs and res.bias_line_id:
        y_max = max(max(ys) * 1.2, (res.idq_ma if math.isfinite(res.idq_ma) else 0) * 1.5, 1.0)
        bx, by = [], []
        for xv, yv in zip(res.bias_line_vgs, res.bias_line_id):
            if min(xs) - 1 <= xv <= max(xs) + 1 and -y_max * 0.2 <= yv <= y_max * 1.2:
                bx.append(xv); by.append(yv)
        if len(bx) >= 2:
            ax.plot(bx, by, '--', color='#f28e2b', linewidth=2.0, label='Bias Relation (circuit)')
    if math.isfinite(res.vgsq_v) and math.isfinite(res.idq_ma):
        ax.scatter([res.vgsq_v], [res.idq_ma], color='#d62728', s=60, zorder=5, label='Q-point')
        ax.annotate(f"Q ({res.vgsq_v:.3f} V, {res.idq_ma:.3f} mA)", xy=(res.vgsq_v, res.idq_ma),
                    xytext=(8, 8), textcoords='offset points', fontsize=8,
                    bbox=dict(boxstyle='round,pad=0.25', fc='#fff8d6', ec='#d4a72c'))
    ax.set_title('Transfer Curve + Bias Relation (intersection = Q-point)')
    ax.set_xlabel('VGS (V)')
    ax.set_ylabel('ID (mA)')
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=8)
    ax.set_facecolor('#fbfdff')
    transfer_svg = fig_to_svg(fig)

    # Load line plot
    fig, ax = plt.subplots(figsize=(6.6, 3.9), facecolor='white')
    if res.load_line_vds and res.load_line_id:
        ax.plot(res.load_line_vds, res.load_line_id, color='#2ca02c', linewidth=2.2, label='Drain DC Load Line')
    if math.isfinite(res.vdsq_v) and math.isfinite(res.idq_ma):
        ax.scatter([res.vdsq_v], [res.idq_ma], color='#d62728', s=60, zorder=5, label='Q-point')
        ax.annotate(f"Q ({res.vdsq_v:.3f} V, {res.idq_ma:.3f} mA)", xy=(res.vdsq_v, res.idq_ma),
                    xytext=(8, 8), textcoords='offset points', fontsize=8,
                    bbox=dict(boxstyle='round,pad=0.25', fc='#fff8d6', ec='#d4a72c'))
    ax.set_title('Drain DC Load Line and Q-point')
    ax.set_xlabel('VDS (V)')
    ax.set_ylabel('ID (mA)')
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=8)
    ax.set_facecolor('#fbfdff')
    if res.load_line_vds:
        xmax = max(max(res.load_line_vds) * 1.05, (res.vdsq_v if math.isfinite(res.vdsq_v) else 0) * 1.2, 1)
        ymax = max(max(res.load_line_id) * 1.2, (res.idq_ma if math.isfinite(res.idq_ma) else 0) * 1.4, 1)
        ax.set_xlim(left=min(0, -xmax * 0.02), right=xmax)
        ax.set_ylim(bottom=min(0, -ymax * 0.05), top=ymax)
    load_svg = fig_to_svg(fig)
    return transfer_svg, load_svg
def result_payload(case_id, values, res):
    transfer_svg, load_svg = build_plots_svg(res, CASES[case_id]["device"], values)
    def n(v):
        return None if (v is None or (isinstance(v,float) and (math.isnan(v) or math.isinf(v)))) else round(float(v), 9)
    case = CASES[case_id]
    device_name = {"JFET":"JFET (N-channel)", "DMOS":"d-MOSFET depletion (N-channel)", "EMOS":"e-MOSFET enhancement (N-channel)"}[case["device"]]
    bias_name = case.get("bias", res.bias_method or "")
    steps = []
    steps.extend(res.equations)
    input_parts = [f"{FIELD_META.get(k, {}).get('label', k)}={values[k]} {FIELD_META.get(k, {}).get('unit', '')}".strip() for k in case['fields']]
    steps.append(f"แทนค่าอินพุตชุดปัจจุบัน: {', '.join(input_parts)}")
    if math.isfinite(res.vgsq_v): steps.append(f"คำนวณได้ VGSQ = {res.vgsq_v:.6f} V")
    if math.isfinite(res.idq_ma):  steps.append(f"คำนวณได้ IDQ = {res.idq_ma:.6f} mA")
    if math.isfinite(res.vg_v):    steps.append(f"คำนวณได้ VG = {res.vg_v:.6f} V (อ้างอิงกราวด์)")
    if math.isfinite(res.vs_v):    steps.append(f"คำนวณได้ VS = {res.vs_v:.6f} V (อ้างอิงกราวด์, VS = ID*RS หรือ 0)")
    if math.isfinite(res.vd_v):    steps.append(f"คำนวณได้ VD = {res.vd_v:.6f} V (อ้างอิงกราวด์, VD = VDD - ID*RD)")
    if math.isfinite(res.vdsq_v):  steps.append(f"คำนวณได้ VDSQ = VD - VS = {res.vdsq_v:.6f} V")
    steps.append("ตรวจ operating region: JFET/d-MOSFET ต้อง VDS >= VGS-VP (saturation โดย Shockley), e-MOSFET ต้อง VGS>VTH และ VDS >= VGS-VTH")
    return {
        "ok": True,
        "case_id": case_id,
        "case_label": case["label"],
        "device": device_name,
        "bias_method": bias_name,
        "inputs": values,
        "result": {
            "IDQ_mA": n(res.idq_ma),
            "VGSQ_V": n(res.vgsq_v),
            "VDSQ_V": n(res.vdsq_v),
            "VG_V": n(res.vg_v),
            "VS_V": n(res.vs_v),
            "VD_V": n(res.vd_v),
            "status": res.status,
            "warnings": res.warnings,
            "equations": res.equations,
            "steps": steps,
            "checks": res.checks,
        },
        "plots": {
            "transfer_svg": transfer_svg,
            "loadline_svg": load_svg,
        }
    }


HTML = r"""<!doctype html>
<html lang="th">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Lab 06 - FET Bias & Q-Point Analyzer</title>
  <style>
    :root{
      --bg:#f4f9fd; --card:#ffffff; --ink:#17324d; --muted:#557089; --line:#d7e6f3;
      --accent:#2b7bbb; --accent2:#eaf4fb; --warn:#b45309; --bad:#b42318; --good:#1f7a45;
    }
    *{box-sizing:border-box}
    body{margin:0;font-family:Segoe UI,Tahoma,sans-serif;background:linear-gradient(180deg,#f7fbff,#eef6fc);color:var(--ink)}
    .wrap{max-width:1520px;margin:0 auto;padding:18px}
    h1{margin:0 0 4px;font-size:28px;color:#12507f}
    .sub{color:var(--muted);margin-bottom:14px;line-height:1.45}
    .grid{display:grid;grid-template-columns:450px 1fr;gap:14px;align-items:start}
    .card{background:var(--card);border:1px solid var(--line);border-radius:14px;box-shadow:0 2px 8px rgba(18,52,84,.04)}
    .card h2{margin:0;padding:12px 14px;border-bottom:1px solid var(--line);font-size:16px;color:#12507f}
    .card .body{padding:14px}
    label{display:block;font-size:13px;margin:8px 0 4px;color:#234a67;font-weight:600}
    select,input{width:100%;padding:9px 10px;border:1px solid #bfd5e8;border-radius:10px;background:#fbfeff;color:var(--ink);font-size:14px}
    input:focus,select:focus{outline:2px solid #cfe7fb;border-color:#7fb2dd}
    .row{display:grid;grid-template-columns:1fr 110px;gap:8px;align-items:end}
    .unit{padding:9px 10px;border:1px solid #e1ebf4;background:#f6faff;border-radius:10px;color:#4d6c86;font-size:13px}
    .hint{font-size:12px;color:#5a748b;margin-top:3px;line-height:1.35}
    .btns{display:flex;gap:8px;margin-top:14px;flex-wrap:wrap}
    button{border:0;border-radius:10px;padding:10px 14px;font-weight:700;cursor:pointer}
    .primary{background:var(--accent);color:white}
    .secondary{background:#eaf3fa;color:#15507a}
    .msg{margin-top:10px;padding:10px 12px;border-radius:10px;font-size:13px;display:none;line-height:1.4}
    .msg.bad{display:block;background:#fff1f1;color:var(--bad);border:1px solid #f4caca}
    .msg.good{display:block;background:#effaf3;color:var(--good);border:1px solid #cdebd8}
    .results{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
    .metric{background:#f8fcff;border:1px solid var(--line);border-radius:12px;padding:12px}
    .metric .k{font-size:12px;color:var(--muted);line-height:1.3}
    .metric .v{font-size:24px;font-weight:800;color:#124f7d;margin-top:4px}
    .metric .u{font-size:12px;color:var(--muted);margin-left:4px}
    .status{margin-top:10px;padding:10px 12px;border-radius:10px;background:#f7fbff;border:1px solid var(--line);white-space:pre-wrap;line-height:1.45}
    .plots{display:grid;grid-template-columns:1fr;gap:12px}
    .plotbox{border:1px solid var(--line);border-radius:12px;padding:8px;background:#fff;overflow:auto}
    .plotbox svg{width:100%;height:auto;display:block}
    .small{font-size:12px;color:var(--muted)}
    .two{display:grid;grid-template-columns:1fr 1fr;gap:12px}
    .badge{display:inline-block;padding:4px 8px;border-radius:999px;background:#eef6fd;border:1px solid #d6e8f7;font-size:12px;color:#245d84;margin-right:6px;margin-bottom:6px}
    .circuit{margin-top:10px;border:1px solid var(--line);border-radius:12px;background:#fcfeff;padding:10px}
    .circuit svg{width:100%;height:auto;display:block}
    @media (max-width:1100px){.grid{grid-template-columns:1fr}.two{grid-template-columns:1fr}.results{grid-template-columns:repeat(2,minmax(0,1fr))}}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>FET Bias & Q-Point Analyzer (Lab 06)</h1>
    <div class="sub">Web UI สำหรับตรวจคำตอบ DC Bias ของ FET (N-channel) — เลือกชนิดอุปกรณ์และวงจรไบอัส ปรับพารามิเตอร์ แล้วดูผล <b>IDQ, VGSQ, VDSQ</b> พร้อม <b>VG, VS, VD</b>, สมการ, เงื่อนไขโมเดล และกราฟ (Transfer/Bias intersection + Drain Load Line) แบบอัปเดตตามอินพุตชุดเดียวกัน</div>

    <div class="grid">
      <div class="card">
        <h2>1) เลือกอุปกรณ์ / วงจร / พารามิเตอร์</h2>
        <div class="body">
          <label for="deviceSel">ชนิด FET</label>
          <select id="deviceSel">
            <option value="JFET">JFET (N-channel)</option>
            <option value="DMOS">d-MOSFET depletion (N-channel)</option>
            <option value="EMOS">e-MOSFET enhancement (N-channel)</option>
          </select>

          <label for="biasSel">วงจรไบอัส (แสดงเฉพาะวงจรที่เหมาะกับอุปกรณ์ที่เลือก)</label>
          <select id="biasSel"></select>

          <div id="caseNote" class="hint" style="margin-top:8px"></div>
          <div class="circuit" id="circuitBox"></div>

          <div id="formArea" style="margin-top:10px"></div>

          <div class="btns">
            <button class="primary" id="calcBtn">คำนวณ / อัปเดตกราฟ</button>
            <button class="secondary" id="resetBtn" type="button">รีเซ็ตค่าเริ่มต้นของวงจรนี้</button>
          </div>
          <div id="msg" class="msg"></div>

          <div class="hint" style="margin-top:12px">
            <b>การอ้างอิงและหน่วย:</b> แรงดันทุกค่าอ้างอิงกราวด์ (GND = 0 V) ยกเว้น VGS/VDS ที่ระบุเป็นความต่างขั้ว. หน่วย: V, mA, kOhm, mA/V²<br>
            <b>ถ้าข้อมูลผิด/ไม่สมเหตุสมผล:</b> ระบบจะแจ้งให้พิมพ์ใหม่ และไม่ใช้คำตอบเดิมเป็นผลใหม่ (ER-02)<br>
            <b>RG (DC ideal):</b> สำหรับ gate ของ FET สมมติ IG≈0 ทำให้ RG ไม่เปลี่ยน Q-point ใน DC ideal (แต่ในวงจรจริงมีผลเรื่อง leakage/noise/coupling)
          </div>
        </div>
      </div>

      <div class="card">
        <h2>2) ผลลัพธ์ Q-point + การอธิบาย</h2>
        <div class="body">
          <div id="metaLine" style="margin-bottom:10px"></div>
          <div class="results">
            <div class="metric"><div class="k">IDQ (กระแสเดรนที่จุดทำงาน)</div><div class="v" id="idq">-<span class="u">mA</span></div></div>
            <div class="metric"><div class="k">VGSQ (แรงดัน Gate-Source ที่จุดทำงาน)</div><div class="v" id="vgsq">-<span class="u">V</span></div></div>
            <div class="metric"><div class="k">VDSQ (แรงดัน Drain-Source ที่จุดทำงาน)</div><div class="v" id="vdsq">-<span class="u">V</span></div></div>
            <div class="metric"><div class="k">VG (แรงดันที่ gate, อ้างอิงกราวด์)</div><div class="v" id="vg">-<span class="u">V</span></div></div>
            <div class="metric"><div class="k">VS (แรงดันที่ source, อ้างอิงกราวด์)</div><div class="v" id="vs">-<span class="u">V</span></div></div>
            <div class="metric"><div class="k">VD (แรงดันที่ drain, อ้างอิงกราวด์)</div><div class="v" id="vd">-<span class="u">V</span></div></div>
          </div>

          <div id="statusBox" class="status">พร้อมคำนวณ</div>

          <div class="plots" style="margin-top:12px">
            <div class="plotbox"><div id="plotTransfer"></div></div>
            <div class="plotbox"><div id="plotLoadline"></div></div>
          </div>

          <div class="two" style="margin-top:12px">
            <div>
              <div class="small"><b>สมการที่ใช้ / ขั้นตอนแทนค่า (อ้างอิงอินพุตชุดเดียวกัน)</b></div>
              <div id="eqBox" class="status" style="margin-top:6px"></div>
            </div>
            <div>
              <div class="small"><b>การตรวจเงื่อนไขโมเดล / Operating Status</b></div>
              <div id="checkBox" class="status" style="margin-top:6px"></div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>

<script>
const DEVICE_BIAS_OPTIONS = __DEVICE_BIAS_OPTIONS_JSON__;
const CASES = __CASES_JSON__;
const FIELD_META = __FIELD_META_JSON__;
const CASE_DEFAULTS = __CASE_DEFAULTS_JSON__;

const deviceSel = document.getElementById('deviceSel');
const biasSel = document.getElementById('biasSel');
const formArea = document.getElementById('formArea');
const caseNote = document.getElementById('caseNote');
const msg = document.getElementById('msg');
const circuitBox = document.getElementById('circuitBox');

function showMsg(text, type='bad'){
  msg.className = 'msg ' + (type==='good'?'good':'bad');
  msg.textContent = text;
}
function clearMsg(){ msg.className='msg'; msg.textContent=''; }

function currentCaseId(){
  const dev = deviceSel.value;
  const biasId = biasSel.value;
  const opt = (DEVICE_BIAS_OPTIONS[dev] || []).find(x => x.id === biasId) || (DEVICE_BIAS_OPTIONS[dev]||[])[0];
  return opt ? opt.solver : null;
}

function fillBiasOptions(){
  const dev = deviceSel.value;
  const opts = DEVICE_BIAS_OPTIONS[dev] || [];
  biasSel.innerHTML = '';
  opts.forEach(o => {
    const op = document.createElement('option');
    op.value = o.id; op.textContent = o.label;
    biasSel.appendChild(op);
  });
}

function circuitSvg(device, biasId){
  const W=420,H=246;
  const common = `
  <svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="circuit diagram">
    <style>
      .w{stroke:#35536f;stroke-width:2;fill:none;stroke-linecap:round;stroke-linejoin:round}
      .r{stroke:#35536f;stroke-width:2;fill:#fcfeff}
      .t{font:12px Segoe UI, Arial; fill:#1e3f5a;font-weight:600}
      .s{font:11px Segoe UI, Arial; fill:#567089}
      .b{fill:#f7fbff;stroke:#cfe0ee;stroke-width:1.5}
    </style>
    <rect x="1" y="1" width="${W-2}" height="${H-2}" rx="10" class="b"/>
    <text x="12" y="20" class="t">แผนผังวงจร DC bias (อ้างอิงกราวด์ 0 V)</text>
    <text x="12" y="36" class="s">N-channel, ID ไหลจาก D ลง S (โดยประมาณ DC)</text>
  `;
  let fet = '';
  if (device === 'JFET') {
    // N-channel JFET: gate arrow points inward (toward channel)
    fet = `
      <line x1="260" y1="86" x2="260" y2="154" class="w"/>
      <line x1="210" y1="120" x2="260" y2="120" class="w"/>
      <polygon points="258,120 245,114 245,126" fill="#35536f"/>
      <line x1="260" y1="90" x2="320" y2="90" class="w"/>
      <line x1="260" y1="150" x2="320" y2="150" class="w"/>
      <text x="274" y="84" class="s">D</text>
      <text x="215" y="112" class="s">G</text>
      <text x="274" y="166" class="s">S</text>
    `;
  } else if (device === 'DMOS') {
    // N-channel depletion MOSFET: insulated gate + continuous channel
    fet = `
      <line x1="260" y1="86" x2="260" y2="154" class="w" style="stroke-width:3"/>
      <line x1="246" y1="88" x2="246" y2="152" class="w"/>
      <line x1="210" y1="120" x2="246" y2="120" class="w"/>
      <line x1="260" y1="90" x2="320" y2="90" class="w"/>
      <line x1="260" y1="150" x2="320" y2="150" class="w"/>
      <line x1="260" y1="120" x2="320" y2="120" class="w"/>
      <line x1="320" y1="120" x2="320" y2="150" class="w"/>
      <polygon points="262,120 274,114 274,126" fill="#35536f"/>
      <text x="274" y="84" class="s">D</text>
      <text x="215" y="112" class="s">G</text>
      <text x="274" y="166" class="s">S</text>
    `;
  } else {
    // N-channel enhancement MOSFET: insulated gate + broken channel
    fet = `
      <line x1="260" y1="84" x2="260" y2="100" class="w"/>
      <line x1="260" y1="112" x2="260" y2="128" class="w"/>
      <line x1="260" y1="140" x2="260" y2="156" class="w"/>
      <line x1="246" y1="88" x2="246" y2="152" class="w"/>
      <line x1="210" y1="120" x2="246" y2="120" class="w"/>
      <line x1="260" y1="90" x2="320" y2="90" class="w"/>
      <line x1="260" y1="150" x2="320" y2="150" class="w"/>
      <line x1="260" y1="120" x2="320" y2="120" class="w"/>
      <line x1="320" y1="120" x2="320" y2="150" class="w"/>
      <polygon points="262,120 274,114 274,126" fill="#35536f"/>
      <text x="274" y="84" class="s">D</text>
      <text x="215" y="112" class="s">G</text>
      <text x="274" y="166" class="s">S</text>
    `;
  }
  let wires = '';
  let parts = '';
  wires += `<line x1="320" y1="90" x2="320" y2="40" class="w"/>`;
  parts += `<rect x="308" y="50" width="24" height="32" rx="2" class="r"/><text x="336" y="70" class="s">RD</text>`;
  wires += `<line x1="300" y1="40" x2="340" y2="40" class="w"/><text x="344" y="44" class="s">VDD</text>`;
  wires += `<line x1="320" y1="150" x2="320" y2="225" class="w"/>`;
  if (biasId === 'self' || biasId === 'vdiv') {
    parts += `<rect x="308" y="172" width="24" height="32" rx="2" class="r"/><text x="336" y="192" class="s">RS</text>`;
  }
  wires += `<line x1="300" y1="225" x2="340" y2="225" class="w"/><line x1="307" y1="232" x2="333" y2="232" class="w"/><line x1="314" y1="239" x2="326" y2="239" class="w"/><text x="344" y="230" class="s">GND</text>`;
  if (biasId === 'fixed') {
    wires += `<line x1="210" y1="120" x2="140" y2="120" class="w"/><line x1="140" y1="120" x2="140" y2="160" class="w"/>`;
    parts += `<line x1="128" y1="160" x2="152" y2="160" class="w"/><line x1="132" y1="168" x2="148" y2="168" class="w"/><line x1="140" y1="168" x2="140" y2="225" class="w"/><text x="98" y="156" class="s">VGG</text>`;
    wires += `<line x1="140" y1="225" x2="300" y2="225" class="w"/>`;
  } else if (biasId === 'self') {
    wires += `<line x1="210" y1="120" x2="150" y2="120" class="w"/><line x1="150" y1="120" x2="150" y2="225" class="w"/><line x1="150" y1="225" x2="300" y2="225" class="w"/>`;
    parts += `<text x="72" y="116" class="s">VG≈0 (IG≈0)</text>`;
  } else if (biasId === 'vdiv') {
    wires += `<line x1="210" y1="120" x2="150" y2="120" class="w"/><line x1="150" y1="40" x2="150" y2="225" class="w"/>`;
    parts += `<rect x="138" y="60" width="24" height="32" rx="2" class="r"/><text x="166" y="80" class="s">R1</text>`;
    parts += `<rect x="138" y="148" width="24" height="32" rx="2" class="r"/><text x="166" y="168" class="s">R2</text>`;
    parts += `<circle cx="150" cy="120" r="3" fill="#35536f"/>`;
    wires += `<line x1="150" y1="40" x2="300" y2="40" class="w"/>`;
    wires += `<line x1="150" y1="225" x2="300" y2="225" class="w"/>`;
    parts += `<text x="86" y="124" class="s">VG node</text>`;
  } else if (biasId === 'feedback') {
    // Route RG cleanly from Gate node (150,120) up above FET and down to Drain node (320,90) below RD
    wires += `<line x1="210" y1="120" x2="150" y2="120" class="w"/><line x1="150" y1="120" x2="150" y2="66" class="w"/>`;
    wires += `<line x1="150" y1="66" x2="290" y2="66" class="w"/><line x1="290" y1="66" x2="290" y2="90" class="w"/>`;
    parts += `<rect x="200" y="54" width="44" height="24" rx="2" class="r"/><text x="213" y="48" class="s">RG</text>`;
    parts += `<circle cx="290" cy="90" r="3" fill="#35536f"/>`;
    parts += `<text x="58" y="138" class="s">IG≈0, VGS≈VDS</text>`;
  }
  let devNote = device === 'EMOS' ? 'e-MOSFET (enhancement, VT>0)' : (device === 'DMOS' ? 'd-MOSFET (depletion, VP<0, VGS ได้ทั้ง +/-)' : 'JFET (VP<0)');
  parts += `<text x="12" y="${H-10}" class="s">${devNote}</text>`;
  return common + wires + fet + parts + '</svg>';
}

function biasExplanation(device, biasId){
  const common = {
    fixed: 'Fixed Bias: ตั้ง VGG โดยตรง ทำให้ VGS = VGG (เมื่อ source ลงกราวด์). จุด Q เลื่อนได้ตรง ๆ ตาม VGG.',
    self: 'Self-Bias: VG≈0 และ VS=ID*RS จึงได้ VGS = -ID*RS. RS ช่วยทำให้จุดทำงานนิ่งขึ้น.',
    vdiv: 'Voltage-Divider Bias: VG = VDD*R2/(R1+R2), VS=ID*RS, VGS = VG - ID*RS. R1,R2 ตั้ง VG และ RS ให้ feedback.',
    feedback: 'Drain-to-Gate Feedback: gate ต่อ drain ผ่าน RG (IG≈0) จึง VGS≈VDS และ VDS = VDD - ID*RD. ค่า RG ไม่เปลี่ยน Q-point ใน DC ideal.'
  };
  const dev = {
    JFET: 'JFET ใช้ Shockley: ID=IDSS(1-VGS/VP)^2 (VP=VGS(off)<0). ช่วงใช้ได้โดยทั่วไป: VP <= VGS <= 0 และตรวจ VDS >= VGS-VP.',
    DMOS: 'd-MOSFET ใช้ Shockley: ID=IDSS(1-VGS/VP)^2 (VP<0). ทำงานได้ทั้ง VGS ลบ/0/บวก แต่ยังต้องตรวจ VDS >= VGS-VP.',
    EMOS: 'e-MOSFET ใช้ square-law: ID=k(VGS-VT)^2 เมื่อ VGS>VT (VT>0) และตรวจ VDS >= VGS-VT; ถ้า VGS<=VT เป็น cutoff.'
  };
  return `<b>${dev[device] || ''}</b><br>${common[biasId] || ''}<br><span class="small">ระบบแสดงเฉพาะพารามิเตอร์ที่เกี่ยวข้องกับวงจรนี้ และอัปเดตผลจากอินพุตชุดปัจจุบันเท่านั้น</span>`;
}

function renderForm(){
  const caseId = currentCaseId();
  const meta = CASES[caseId];
  caseNote.innerHTML = `<b>${meta.label}</b><br>${biasExplanation(deviceSel.value, biasSel.value)}`;
  circuitBox.innerHTML = circuitSvg(deviceSel.value, biasSel.value);
  formArea.innerHTML = '';
  const defaults = CASE_DEFAULTS[caseId] || {};
  meta.fields.forEach(f => {
    const fm = FIELD_META[f];
    const wrap = document.createElement('div');
    wrap.style.marginBottom = '10px';
    wrap.innerHTML = `
      <label>${fm.label}</label>
      <div class="row">
        <input id="in_${f}" data-field="${f}" inputmode="decimal" value="${defaults[f] ?? fm.default}" />
        <div class="unit">${fm.unit}</div>
      </div>
      <div class="hint">${fm.hint}<br><span style="color:#47657f">ผลต่อสมการ/จุด Q: ${fm.affects || '-'}</span></div>
    `;
    formArea.appendChild(wrap);
  });

  if (deviceSel.value === 'EMOS' && biasSel.value === 'feedback') {
    const fm = FIELD_META['RG_kOhm'];
    const wrap = document.createElement('div');
    wrap.style.marginBottom = '10px';
    wrap.innerHTML = `
      <label>${fm.label} (แสดงเพื่ออธิบายวงจร)</label>
      <div class="row">
        <input id="in_RG_kOhm" data-field="RG_kOhm" inputmode="decimal" value="${(CASE_DEFAULTS[caseId]||{}).RG_kOhm ?? 1000}" />
        <div class="unit">${fm.unit}</div>
      </div>
      <div class="hint">${fm.hint}<br><span style="color:#47657f">ผลต่อสมการ/จุด Q: ${fm.affects}</span></div>
    `;
    formArea.appendChild(wrap);
  }

  formArea.querySelectorAll('input').forEach(inp => {
    inp.addEventListener('change', () => calculate());
    inp.addEventListener('keydown', (e) => { if(e.key==='Enter'){ e.preventDefault(); calculate(); } });
  });
}

function collectInputs(){
  const caseId = currentCaseId();
  const meta = CASES[caseId];
  const out = {};
  for (const f of meta.fields){
    const el = document.getElementById('in_'+f);
    out[f] = el ? el.value.trim() : '';
  }
  const rg = document.getElementById('in_RG_kOhm');
  if (rg) out['RG_kOhm'] = rg.value.trim();
  return out;
}

function fmt(v, digits=6){
  if (v === null || v === undefined || Number.isNaN(v)) return '-';
  const n = Number(v);
  if (!Number.isFinite(n)) return '-';
  return n.toFixed(digits);
}

function renderResult(payload){
  const r = payload.result;
  document.getElementById('metaLine').innerHTML = `
    <span class="badge">Device: ${payload.device}</span>
    <span class="badge">Bias method: ${payload.bias_method}</span>
    <span class="badge">Input set: ปัจจุบัน (คำนวณสด)</span>`;
  document.getElementById('idq').innerHTML  = `${fmt(r.IDQ_mA,6)}<span class="u">mA</span>`;
  document.getElementById('vgsq').innerHTML = `${fmt(r.VGSQ_V,6)}<span class="u">V</span>`;
  document.getElementById('vdsq').innerHTML = `${fmt(r.VDSQ_V,6)}<span class="u">V</span>`;
  document.getElementById('vg').innerHTML = `${fmt(r.VG_V,6)}<span class="u">V</span>`;
  document.getElementById('vs').innerHTML = `${fmt(r.VS_V,6)}<span class="u">V</span>`;
  document.getElementById('vd').innerHTML = `${fmt(r.VD_V,6)}<span class="u">V</span>`;

  let status = `Operating Status / Warning: ${r.status || '-'}\n`;
  status += `Device & Bias Method: ${payload.device} | ${payload.bias_method}\n`;
  status += `การตีความ: IDQ คือกระแส drain ที่จุดทำงาน, VGSQ คือแรงดัน gate-source ที่จุดทำงาน, VDSQ คือแรงดัน drain-source ที่จุดทำงาน\n`;
  status += `แรงดันโหนด (อ้างอิงกราวด์): VG=${fmt(r.VG_V,6)} V, VS=${fmt(r.VS_V,6)} V, VD=${fmt(r.VD_V,6)} V`;
  if (r.warnings && r.warnings.length){
    status += '\n\nคำเตือน/เหตุผลที่ไม่รับรอง:\n- ' + r.warnings.join('\n- ');
  } else {
    status += '\n\nคำเตือน: ไม่มี (เงื่อนไขที่ตรวจสอบผ่านภายใต้แบบจำลองที่ใช้)';
  }
  document.getElementById('statusBox').textContent = status;
  const steps = (r.steps && r.steps.length ? r.steps : r.equations || []);
  document.getElementById('eqBox').textContent = steps.map((e,i)=>`${i+1}. ${e}`).join('\n');
  const checks = r.checks || {};
  const lines = [];
  for (const [k,v] of Object.entries(checks)){
    lines.push(`${k}: ${typeof v === 'number' ? fmt(v,9) : v}`);
  }
  lines.push('เกณฑ์: ใช้สมการอุปกรณ์ตามชนิด FET + สมการ bias ของวงจรที่เลือก + KVL โหลดไลน์ drain');
  lines.push('เงื่อนไขสำคัญ: JFET/d-MOSFET Shockley saturation -> VDS >= VGS-VP; e-MOSFET -> VGS>VTH และ VDS >= VGS-VTH');
  lines.push('ER-02: ถ้าไม่ผ่านเงื่อนไข/ไม่มี physical root/อินพุตไม่สมเหตุสมผล จะไม่ยืนยันว่าเป็น Operating Point ที่ถูกต้อง และจะไม่แสดงคำตอบเดิมเป็นผลใหม่');
  document.getElementById('checkBox').textContent = lines.join('\n');

  document.getElementById('plotTransfer').innerHTML = payload.plots.transfer_svg;
  document.getElementById('plotLoadline').innerHTML = payload.plots.loadline_svg;
}

function clearResultDisplay(note){
  document.getElementById('idq').innerHTML  = `-<span class="u">mA</span>`;
  document.getElementById('vgsq').innerHTML = `-<span class="u">V</span>`;
  document.getElementById('vdsq').innerHTML = `-<span class="u">V</span>`;
  document.getElementById('vg').innerHTML = `-<span class="u">V</span>`;
  document.getElementById('vs').innerHTML = `-<span class="u">V</span>`;
  document.getElementById('vd').innerHTML = `-<span class="u">V</span>`;
  document.getElementById('statusBox').textContent = note || 'ยังไม่มีผลลัพธ์ที่ยืนยันได้';
  document.getElementById('eqBox').textContent = '';
  document.getElementById('checkBox').textContent = '';
  document.getElementById('plotTransfer').innerHTML = '<div class="small" style="padding:20px;color:#7a5a00">ไม่มีกราฟใหม่ เพราะข้อมูล/เงื่อนไขไม่ถูกต้อง หรือยังไม่ได้คำนวณชุดนี้</div>';
  document.getElementById('plotLoadline').innerHTML = '<div class="small" style="padding:20px;color:#7a5a00">ไม่มีกราฟใหม่ เพราะข้อมูล/เงื่อนไขไม่ถูกต้อง หรือยังไม่ได้คำนวณชุดนี้</div>';
}

async function calculate(){
  clearMsg();
  const caseId = currentCaseId();
  const inputs = collectInputs();
  try{
    const resp = await fetch('/api/calculate', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({case_id: caseId, inputs})
    });
    const data = await resp.json();
    if(!resp.ok || !data.ok){
      clearResultDisplay('อินพุตไม่ถูกต้อง/ไม่สมบูรณ์: ' + (data.error || 'กรุณาพิมพ์ใหม่') + '\nระบบไม่แสดงคำตอบเดิมเป็นผลใหม่');
      showMsg(data.error || 'ข้อมูลไม่ถูกต้อง (กรุณาพิมพ์ใหม่)', 'bad');
      return;
    }
    renderResult(data);
    const ok = (data.result.status || '').startsWith('PASS');
    showMsg(ok ? 'คำนวณและอัปเดตกราฟแล้ว (ผลลัพธ์อ้างอิงอินพุตชุดปัจจุบัน)' : 'คำนวณแล้ว แต่ไม่ยืนยันเป็น Operating Point ที่ถูกต้อง (ดูคำเตือน/เงื่อนไขโมเดล)', ok ? 'good' : 'bad');
  }catch(err){
    clearResultDisplay('เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ จึงไม่อัปเดตผลลัพธ์');
    showMsg('เชื่อมต่อเซิร์ฟเวอร์ไม่ได้: ' + err.message + ' (ตรวจว่าได้รัน python lab06_web.py และอย่าปิดหน้าต่างเซิร์ฟเวอร์)', 'bad');
  }
}

function resetDefaults(){
  renderForm();
  clearMsg();
  calculate();
}

function onDeviceChange(){
  fillBiasOptions();
  renderForm();
  calculate();
}

function onBiasChange(){
  renderForm();
  calculate();
}

deviceSel.addEventListener('change', onDeviceChange);
biasSel.addEventListener('change', onBiasChange);
document.getElementById('calcBtn').addEventListener('click', calculate);
document.getElementById('resetBtn').addEventListener('click', resetDefaults);

fillBiasOptions();
renderForm();
calculate();
</script>
</body>
</html>
"""


def get_html():
    html = HTML
    html = html.replace('__DEVICE_BIAS_OPTIONS_JSON__', json.dumps(DEVICE_BIAS_OPTIONS, ensure_ascii=False))
    html = html.replace('__CASES_JSON__', json.dumps(CASES, ensure_ascii=False))
    html = html.replace('__FIELD_META_JSON__', json.dumps(FIELD_META, ensure_ascii=False))
    html = html.replace('__CASE_DEFAULTS_JSON__', json.dumps(CASE_DEFAULTS, ensure_ascii=False))
    return html


class Handler(BaseHTTPRequestHandler):
    def _send(self, status=200, content_type='text/html; charset=utf-8', body=b''):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == '/' or path == '/index.html':
            body = get_html().encode('utf-8')
            return self._send(200, 'text/html; charset=utf-8', body)
        if path == '/api/health':
            return self._send(200, 'application/json; charset=utf-8', json.dumps({'ok':True}).encode('utf-8'))
        return self._send(404, 'text/plain; charset=utf-8', b'Not Found')

    def do_POST(self):
        path = urlparse(self.path).path
        if path != '/api/calculate':
            return self._send(404, 'application/json; charset=utf-8', json.dumps({'ok':False,'error':'Not found'}).encode('utf-8'))
        try:
            length = int(self.headers.get('Content-Length', '0'))
            raw = self.rfile.read(length).decode('utf-8')
            payload = json.loads(raw or '{}')
            case_id = payload.get('case_id')
            inputs = payload.get('inputs', {})
            if case_id not in CASES:
                return self._send(400, 'application/json; charset=utf-8', json.dumps({'ok':False,'error':'กรุณาเลือกชนิด FET และวงจรไบอัสให้ถูกต้อง'}, ensure_ascii=False).encode('utf-8'))
            clean, err = validate_inputs(case_id, inputs)
            if err:
                return self._send(400, 'application/json; charset=utf-8', json.dumps({'ok':False,'error':err}, ensure_ascii=False).encode('utf-8'))
            res = solve_case(case_id, clean)
            out = result_payload(case_id, clean, res)
            return self._send(200, 'application/json; charset=utf-8', json.dumps(out, ensure_ascii=False).encode('utf-8'))
        except Exception as e:
            return self._send(500, 'application/json; charset=utf-8', json.dumps({'ok':False,'error':f'คำนวณไม่ได้: {e}'}, ensure_ascii=False).encode('utf-8'))

    def log_message(self, format, *args):
        sys.stdout.write("[lab06-web] " + (format % args) + "\n")


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Lab 06 Web UI running at http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
