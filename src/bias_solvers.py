"""
bias_solvers.py - Solve DC Q-point for EE01-EE09 cases.

Units: V, mA, kOhm (mA*kOhm = V)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

from fet_models import jfet_id, dmos_id, emos_id


@dataclass
class SolveResult:
    ok: bool
    vgsq_v: float = float("nan")
    idq_ma: float = float("nan")
    vdsq_v: float = float("nan")
    vg_v: float = float("nan")
    vs_v: float = float("nan")
    vd_v: float = float("nan")
    status: str = ""
    warnings: list[str] = field(default_factory=list)
    equations: list[str] = field(default_factory=list)
    checks: dict = field(default_factory=dict)
    # for plotting transfer+bias line
    bias_line_vgs: list[float] = field(default_factory=list)
    bias_line_id: list[float] = field(default_factory=list)
    load_line_vds: list[float] = field(default_factory=list)
    load_line_id: list[float] = field(default_factory=list)
    device: str = ""
    case_id: str = ""
    bias_method: str = ""


def _is_num(x) -> bool:
    try:
        v = float(x)
        return math.isfinite(v)
    except Exception:
        return False


def validate_positive(name: str, value: float) -> str | None:
    if not _is_num(value):
        return f"{name} ต้องเป็นตัวเลข"
    if value <= 0:
        return f"{name} ต้องมากกว่า 0"
    return None


def validate_non_negative(name: str, value: float) -> str | None:
    if not _is_num(value):
        return f"{name} ต้องเป็นตัวเลข"
    if value < 0:
        return f"{name} ต้องไม่ติดลบ"
    return None


def validate_negative(name: str, value: float) -> str | None:
    if not _is_num(value):
        return f"{name} ต้องเป็นตัวเลข"
    if value >= 0:
        return f"{name} ต้องเป็นค่าลบ (สำหรับ N-channel)"
    return None


def _bisection(f: Callable[[float], float], a: float, b: float, tol: float = 1e-9, max_iter: int = 300):
    fa = f(a)
    fb = f(b)
    if not (math.isfinite(fa) and math.isfinite(fb)):
        return None
    if abs(fa) <= tol:
        return a
    if abs(fb) <= tol:
        return b
    if fa * fb > 0:
        # try scan for sign change
        n = 200
        prev_x = a
        prev_f = fa
        for i in range(1, n + 1):
            x = a + (b - a) * i / n
            fx = f(x)
            if not math.isfinite(fx):
                prev_x, prev_f = x, fx
                continue
            if abs(fx) <= tol:
                return x
            if math.isfinite(prev_f) and prev_f * fx < 0:
                a, b, fa, fb = prev_x, x, prev_f, fx
                break
            prev_x, prev_f = x, fx
        else:
            return None
    for _ in range(max_iter):
        m = (a + b) / 2.0
        fm = f(m)
        if not math.isfinite(fm):
            return None
        if abs(fm) <= tol or (b - a) / 2 <= tol:
            return m
        if fa * fm < 0:
            b, fb = m, fm
        else:
            a, fa = m, fm
    return (a + b) / 2.0


def _drain_load_line(vdd_v: float, rd_kohm: float, rs_kohm: float, n: int = 200):
    r_total = rd_kohm + rs_kohm
    if r_total <= 0:
        # degenerate
        vds = [0.0, vdd_v]
        ids = [0.0, 0.0]
        return vds, ids
    id_max = vdd_v / r_total
    vds0 = 0.0
    vds1 = vdd_v
    vds_list = [vds0 + (vds1 - vds0) * i / (n - 1) for i in range(n)]
    id_list = [(vdd_v - vds) / r_total for vds in vds_list]
    return vds_list, id_list


def _result_base(device, case_id):
    r = SolveResult(ok=False, device=device, case_id=case_id)
    return r


def _finalize_common(res: SolveResult, vdd_v: float, rd_kohm: float, rs_kohm: float):
    res.vdsq_v = vdd_v - res.idq_ma * (rd_kohm + rs_kohm)
    vds_line, id_line = _drain_load_line(vdd_v, rd_kohm, rs_kohm)
    res.load_line_vds = vds_line
    res.load_line_id = id_line


# ---------- JFET / d-MOSFET (Shockley) ----------

def _solve_shockley_with_bias(idss, vp, id_from_vgs, vgs_from_id, vgs_min, vgs_max, device_label):
    # solve f(vgs)=id_from_vgs(vgs) - device_id(vgs)=0 by bisection in [vgs_min,vgs_max]
    def id_device(vgs):
        if device_label == "JFET":
            return jfet_id(idss, vp, vgs)
        return dmos_id(idss, vp, vgs)

    def f(vgs):
        return id_from_vgs(vgs) - id_device(vgs)

    root = _bisection(f, vgs_min, vgs_max)
    if root is None:
        return None
    vgsq = root
    idq = id_device(vgsq)
    # cross-check
    idq2 = id_from_vgs(vgsq)
    return vgsq, idq, idq2


def _build_bias_line(vgs_min, vgs_max, id_from_vgs, n=200):
    xs = [vgs_min + (vgs_max - vgs_min) * i / (n - 1) for i in range(n)]
    ys = [id_from_vgs(x) for x in xs]
    return xs, ys


def _check_jfet_region(vgsq, idq, vdsq, vp):
    warnings = []
    sat_limit = vgsq - vp  # VDS >= VGS - VP (Shockley saturation condition)
    if vgsq > 1e-9:
        warnings.append(f"VGSQ={vgsq:.4f} V เป็นบวก: JFET N-channel ไม่ใช้ VGS บวก (เสี่ยง forward-bias gate) จึงไม่ยืนยัน Operating Point ที่ถูกต้อง")
    if vgsq < vp - 1e-9:
        warnings.append(f"VGSQ={vgsq:.4f} V < VP={vp:.4f} V (Cutoff) ไม่อยู่ในช่วงนำกระแสตาม Shockley")
    if vdsq < sat_limit - 1e-9:
        warnings.append(f"VDSQ={vdsq:.4f} V ไม่ผ่านเงื่อนไข saturation (ต้อง VDS >= VGS-VP = {sat_limit:.4f} V) จึงไม่ยืนยัน Operating Point")
    if vdsq < 0:
        warnings.append("VDSQ ติดลบ ไม่สมเหตุสมผลทางกายภาพสำหรับ DC bias นี้")
    return warnings, sat_limit


def _check_dmos_region(vgsq, idq, vdsq, vp):
    warnings = []
    sat_limit = vgsq - vp  # VDS >= VGS - VP
    if vgsq < vp - 1e-9:
        warnings.append(f"VGSQ={vgsq:.4f} V < VP={vp:.4f} V (Cutoff) ไม่อยู่ในช่วงนำกระแสตาม Shockley")
    # d-MOSFET can have VGS>0 (depletion-mode device) but keep sanity note
    if vgsq > abs(vp) * 2 + 5:
        warnings.append("VGSQ สูงมาก อาจอยู่นอกช่วงที่แบบจำลองอย่างง่ายนี้เชื่อถือได้")
    if vdsq < sat_limit - 1e-9:
        warnings.append(f"VDSQ={vdsq:.4f} V ไม่ผ่านเงื่อนไข saturation (ต้อง VDS >= VGS-VP = {sat_limit:.4f} V) จึงไม่ยืนยัน Operating Point")
    if vdsq < 0:
        warnings.append("VDSQ ติดลบ ไม่สมเหตุสมผลทางกายภาพสำหรับ DC bias นี้")
    return warnings, sat_limit


def _check_emos_region(vgsq, idq, vdsq, vth):
    warnings = []
    sat_limit = vgsq - vth  # VDS >= VGS - VTH
    if vgsq <= vth + 1e-9:
        warnings.append(f"VGSQ={vgsq:.4f} V <= VGS(th)={vth:.4f} V (Cutoff) อุปกรณ์ไม่นำกระแสตามแบบจำลองนี้")
    if vdsq < sat_limit - 1e-9:
        warnings.append(f"VDSQ={vdsq:.4f} V ไม่ผ่านเงื่อนไข saturation (ต้อง VDS >= VGS-VTH = {sat_limit:.4f} V) จึงไม่ยืนยัน Operating Point")
    if vdsq < 0:
        warnings.append("VDSQ ติดลบ ไม่สมเหตุสมผลทางกายภาพสำหรับ DC bias นี้")
    return warnings, sat_limit

# ---------- EE01: JFET Fixed Bias ----------

def solve_ee01_jfet_fixed(idss, vp, vdd, rd, vgg):
    res = _result_base("JFET (n-channel)", "EE01")
    res.bias_method = "Fixed Bias"
    res.equations = [
        "Transfer: ID = IDSS * (1 - VGS/VP)^2",
        "Bias (Fixed Bias): VGS = VGG",
        "KVL drain loop: VDS = VDD - ID*RD",
    ]
    vgsq = vgg
    idq = jfet_id(idss, vp, vgsq)
    res.vgsq_v, res.idq_ma = vgsq, idq
    _finalize_common(res, vdd, rd, 0.0)
    res.vg_v = vgg
    res.vs_v = 0.0
    res.vd_v = res.vdsq_v
    res.bias_line_vgs = [vgg, vgg]
    res.bias_line_id = [0.0, max(idss * 1.5, idq * 1.5, 1.0)]
    warnings, sat_limit = _check_jfet_region(vgsq, idq, res.vdsq_v, vp)
    res.warnings = warnings
    res.checks = {"id_from_transfer_mA": idq, "id_from_bias_mA": idq, "error_mA": 0.0, "saturation_limit_v": sat_limit}
    res.ok = True
    res.status = "PASS (ยืนยันเป็น Operating Point ภายใต้สมมติฐานโมเดลที่ตรวจสอบ)" if not warnings else "ไม่ยืนยันเป็น Operating Point ที่ถูกต้อง (ผ่านการคำนวณเชิงตัวเลข แต่ไม่ผ่านเงื่อนไขโมเดล/ช่วงทำงาน)"
    return res


def solve_ee02_jfet_self(idss, vp, vdd, rd, rs):
    res = _result_base("JFET (n-channel)", "EE02")
    res.bias_method = "Self-Bias"
    res.equations = [
        "Transfer: ID = IDSS * (1 - VGS/VP)^2",
        "Bias (Self-Bias): VG~0, VGS = -ID*RS",
        "KVL: VDS = VDD - ID*(RD+RS)",
    ]
    def id_bias(vgs):
        return -vgs / rs
    def f(vgs):
        return id_bias(vgs) - jfet_id(idss, vp, vgs)
    vgsq = _bisection(f, vp, 0.0)
    if vgsq is None:
        res.status = "ไม่พบ Physical Root ที่ใช้ได้ (ไม่ยืนยัน Operating Point)"
        res.warnings.append("ไม่สามารถหาจุด Q ที่สมเหตุสมผลได้")
        _finalize_common(res, vdd, rd, rs)
        return res
    idq = jfet_id(idss, vp, vgsq)
    res.vgsq_v, res.idq_ma = vgsq, idq
    _finalize_common(res, vdd, rd, rs)
    res.vs_v = idq * rs
    res.vg_v = 0.0
    res.vd_v = vdd - idq * rd
    res.bias_line_vgs, res.bias_line_id = _build_bias_line(min(vp, vgsq) - 0.5, 0.5, id_bias)
    warnings, sat_limit = _check_jfet_region(vgsq, idq, res.vdsq_v, vp)
    res.warnings = warnings
    res.checks = {"id_from_transfer_mA": idq, "id_from_bias_mA": id_bias(vgsq), "error_mA": idq - id_bias(vgsq), "saturation_limit_v": sat_limit}
    res.ok = True
    res.status = "PASS (ยืนยันเป็น Operating Point ภายใต้สมมติฐานโมเดลที่ตรวจสอบ)" if not warnings else "ไม่ยืนยันเป็น Operating Point ที่ถูกต้อง (ผ่านการคำนวณเชิงตัวเลข แต่ไม่ผ่านเงื่อนไขโมเดล/ช่วงทำงาน)"
    return res


def solve_ee03_jfet_vdiv(idss, vp, vdd, rd, rs, r1, r2):
    res = _result_base("JFET (n-channel)", "EE03")
    res.bias_method = "Voltage-Divider Bias"
    vg = vdd * r2 / (r1 + r2)
    res.equations = [
        "Transfer: ID = IDSS * (1 - VGS/VP)^2",
        f"Voltage divider: VG = VDD*R2/(R1+R2) = {vg:.6f} V",
        "Bias relation: VGS = VG - ID*RS",
        "KVL: VDS = VDD - ID*(RD+RS)",
    ]
    def id_bias(vgs):
        return (vg - vgs) / rs
    def f(vgs):
        return id_bias(vgs) - jfet_id(idss, vp, vgs)
    vmin = min(vp, vg - idss * rs) - 1.0
    vmax = max(0.5, vg + 0.5)
    vgsq = _bisection(f, vmin, vmax)
    if vgsq is None:
        res.status = "ไม่พบ Physical Root ที่ใช้ได้ (ไม่ยืนยัน Operating Point)"
        res.warnings.append("ไม่สามารถหาจุด Q ที่สมเหตุสมผลได้")
        _finalize_common(res, vdd, rd, rs)
        return res
    idq = jfet_id(idss, vp, vgsq)
    res.vgsq_v, res.idq_ma = vgsq, idq
    _finalize_common(res, vdd, rd, rs)
    res.vg_v = vg
    res.vs_v = idq * rs
    res.vd_v = vdd - idq * rd
    res.bias_line_vgs, res.bias_line_id = _build_bias_line(min(vp, vgsq) - 0.5, max(0.5, vg), id_bias)
    warnings, sat_limit = _check_jfet_region(vgsq, idq, res.vdsq_v, vp)
    res.warnings = warnings
    res.checks = {"VG_V": vg, "id_from_transfer_mA": idq, "id_from_bias_mA": id_bias(vgsq), "error_mA": idq - id_bias(vgsq), "saturation_limit_v": sat_limit}
    res.ok = True
    res.status = "PASS (ยืนยันเป็น Operating Point ภายใต้สมมติฐานโมเดลที่ตรวจสอบ)" if not warnings else "ไม่ยืนยันเป็น Operating Point ที่ถูกต้อง (ผ่านการคำนวณเชิงตัวเลข แต่ไม่ผ่านเงื่อนไขโมเดล/ช่วงทำงาน)"
    return res


def solve_ee04_dmos_fixed(idss, vp, vdd, rd, vgg):
    res = _result_base("d-MOSFET (n-channel)", "EE04")
    res.bias_method = "Fixed Bias"
    res.equations = [
        "Transfer: ID = IDSS * (1 - VGS/VP)^2",
        "Bias (Fixed Bias): VGS = VGG",
        "KVL: VDS = VDD - ID*RD",
        "หมายเหตุ: d-MOSFET ทำงานได้ทั้ง VGS < 0, = 0, > 0",
    ]
    vgsq = vgg
    idq = dmos_id(idss, vp, vgsq)
    res.vgsq_v, res.idq_ma = vgsq, idq
    _finalize_common(res, vdd, rd, 0.0)
    res.vg_v = vgg
    res.vs_v = 0.0
    res.vd_v = res.vdsq_v
    res.bias_line_vgs = [vgg, vgg]
    res.bias_line_id = [0.0, max(idss * 2.0, idq * 1.5, 1.0)]
    warnings, sat_limit = _check_dmos_region(vgsq, idq, res.vdsq_v, vp)
    res.warnings = warnings
    res.checks = {"id_from_transfer_mA": idq, "id_from_bias_mA": idq, "error_mA": 0.0, "saturation_limit_v": sat_limit}
    res.ok = True
    res.status = "PASS (ยืนยันเป็น Operating Point ภายใต้สมมติฐานโมเดลที่ตรวจสอบ)" if not warnings else "ไม่ยืนยันเป็น Operating Point ที่ถูกต้อง (ผ่านการคำนวณเชิงตัวเลข แต่ไม่ผ่านเงื่อนไขโมเดล/ช่วงทำงาน)"
    return res


def solve_ee05_dmos_self(idss, vp, vdd, rd, rs):
    res = _result_base("d-MOSFET (n-channel)", "EE05")
    res.bias_method = "Self-Bias"
    res.equations = [
        "Transfer: ID = IDSS * (1 - VGS/VP)^2",
        "Bias (Self-Bias): VGS = -ID*RS",
        "KVL: VDS = VDD - ID*(RD+RS)",
    ]
    def id_bias(vgs):
        return -vgs / rs
    def f(vgs):
        return id_bias(vgs) - dmos_id(idss, vp, vgs)
    vgsq = _bisection(f, vp, 0.5)
    if vgsq is None:
        res.status = "ไม่พบ Physical Root ที่ใช้ได้ (ไม่ยืนยัน Operating Point)"
        res.warnings.append("ไม่สามารถหาจุด Q ที่สมเหตุสมผลได้")
        _finalize_common(res, vdd, rd, rs)
        return res
    idq = dmos_id(idss, vp, vgsq)
    res.vgsq_v, res.idq_ma = vgsq, idq
    _finalize_common(res, vdd, rd, rs)
    res.vs_v = idq * rs
    res.vg_v = 0.0
    res.vd_v = vdd - idq * rd
    res.bias_line_vgs, res.bias_line_id = _build_bias_line(min(vp, vgsq) - 0.5, 0.5, id_bias)
    warnings, sat_limit = _check_dmos_region(vgsq, idq, res.vdsq_v, vp)
    res.warnings = warnings
    res.checks = {"id_from_transfer_mA": idq, "id_from_bias_mA": id_bias(vgsq), "error_mA": idq - id_bias(vgsq), "saturation_limit_v": sat_limit}
    res.ok = True
    res.status = "PASS (ยืนยันเป็น Operating Point ภายใต้สมมติฐานโมเดลที่ตรวจสอบ)" if not warnings else "ไม่ยืนยันเป็น Operating Point ที่ถูกต้อง (ผ่านการคำนวณเชิงตัวเลข แต่ไม่ผ่านเงื่อนไขโมเดล/ช่วงทำงาน)"
    return res


def solve_ee06_dmos_vdiv(idss, vp, vdd, rd, rs, r1, r2):
    res = _result_base("d-MOSFET (n-channel)", "EE06")
    res.bias_method = "Voltage-Divider Bias"
    vg = vdd * r2 / (r1 + r2)
    res.equations = [
        "Transfer: ID = IDSS * (1 - VGS/VP)^2",
        f"Voltage divider: VG = VDD*R2/(R1+R2) = {vg:.6f} V",
        "Bias relation: VGS = VG - ID*RS",
        "KVL: VDS = VDD - ID*(RD+RS)",
    ]
    def id_bias(vgs):
        return (vg - vgs) / rs
    def f(vgs):
        return id_bias(vgs) - dmos_id(idss, vp, vgs)
    vmin = min(vp, vg - idss * rs * 3) - 2.0
    vmax = max(abs(vp) + 1.0, vg + 1.0)
    vgsq = _bisection(f, vmin, vmax)
    if vgsq is None:
        res.status = "ไม่พบ Physical Root ที่ใช้ได้ (ไม่ยืนยัน Operating Point)"
        res.warnings.append("ไม่สามารถหาจุด Q ที่สมเหตุสมผลได้")
        _finalize_common(res, vdd, rd, rs)
        return res
    idq = dmos_id(idss, vp, vgsq)
    res.vgsq_v, res.idq_ma = vgsq, idq
    _finalize_common(res, vdd, rd, rs)
    res.vg_v = vg
    res.vs_v = idq * rs
    res.vd_v = vdd - idq * rd
    res.bias_line_vgs, res.bias_line_id = _build_bias_line(min(vp, vgsq) - 0.5, max(vg, vgsq) + 0.5, id_bias)
    warnings, sat_limit = _check_dmos_region(vgsq, idq, res.vdsq_v, vp)
    res.warnings = warnings
    res.checks = {"VG_V": vg, "id_from_transfer_mA": idq, "id_from_bias_mA": id_bias(vgsq), "error_mA": idq - id_bias(vgsq), "saturation_limit_v": sat_limit}
    res.ok = True
    res.status = "PASS (ยืนยันเป็น Operating Point ภายใต้สมมติฐานโมเดลที่ตรวจสอบ)" if not warnings else "ไม่ยืนยันเป็น Operating Point ที่ถูกต้อง (ผ่านการคำนวณเชิงตัวเลข แต่ไม่ผ่านเงื่อนไขโมเดล/ช่วงทำงาน)"
    return res

# ---------- EE07: e-MOSFET Fixed Bias ----------

def solve_ee07_emos_fixed(k, vth, vdd, rd, vgg):
    res = _result_base("e-MOSFET (n-channel)", "EE07")
    res.bias_method = "Fixed Bias"
    res.equations = [
        "Transfer: ID = k * (VGS - VTH)^2  (เมื่อ VGS >= VTH)",
        "Bias (Fixed Bias): VGS = VGG",
        "KVL: VDS = VDD - ID*RD",
    ]
    vgsq = vgg
    idq = emos_id(k, vth, vgsq)
    res.vgsq_v, res.idq_ma = vgsq, idq
    _finalize_common(res, vdd, rd, 0.0)
    res.vg_v = vgg
    res.vs_v = 0.0
    res.vd_v = res.vdsq_v
    res.bias_line_vgs = [vgg, vgg]
    res.bias_line_id = [0.0, max(idq * 1.5, k * max(vgg - vth, 0.1) ** 2 * 1.5, 1.0)]
    warnings, sat_limit = _check_emos_region(vgsq, idq, res.vdsq_v, vth)
    if vgg <= vth:
        warnings.insert(0, f"VGG={vgg:.4f} V ไม่มากกว่า VGS(th)={vth:.4f} V ทำให้อุปกรณ์ยังไม่เข้าสภาวะนำกระแส (cutoff)")
    res.warnings = warnings
    res.checks = {"id_from_transfer_mA": idq, "id_from_bias_mA": idq, "error_mA": 0.0, "saturation_limit_v": sat_limit}
    res.ok = True
    res.status = "PASS (ยืนยันเป็น Operating Point ภายใต้สมมติฐานโมเดลที่ตรวจสอบ)" if not warnings else "ไม่ยืนยันเป็น Operating Point ที่ถูกต้อง (ผ่านการคำนวณเชิงตัวเลข แต่ไม่ผ่านเงื่อนไขโมเดล/ช่วงทำงาน)"
    return res


# ---------- EE08: e-MOSFET Voltage-Divider Bias ----------

def solve_ee08_emos_vdiv(k, vth, vdd, rd, rs, r1, r2):
    res = _result_base("e-MOSFET (n-channel)", "EE08")
    res.bias_method = "Voltage-Divider Bias"
    vg = vdd * r2 / (r1 + r2)
    res.equations = [
        "Transfer: ID = k * (VGS - VTH)^2  (เมื่อ VGS >= VTH)",
        f"Voltage divider: VG = VDD*R2/(R1+R2) = {vg:.6f} V",
        "Bias relation: VGS = VG - ID*RS",
        "KVL: VDS = VDD - ID*(RD+RS)",
    ]
    def id_bias(vgs):
        if rs == 0:
            # fixed by divider
            return 0.0
        return (vg - vgs) / rs

    if rs == 0:
        # VGS fixed to VG
        vgsq = vg
        idq = emos_id(k, vth, vgsq)
        res.bias_line_vgs = [vg, vg]
        res.bias_line_id = [0.0, max(idq * 1.5, 1.0)]
    else:
        def f(vgs):
            return id_bias(vgs) - emos_id(k, vth, vgs)
        vmin = min(-1.0, vth - 1.0)
        vmax = max(vg + 1.0, vth + 5.0)
        vgsq = _bisection(f, vmin, vmax)
        if vgsq is None:
            res.status = "ไม่พบ Physical Root ที่ใช้ได้ (ไม่ยืนยัน Operating Point)"
            res.warnings.append("ไม่สามารถหาจุด Q ที่สมเหตุสมผลได้")
            _finalize_common(res, vdd, rd, rs)
            return res
        idq = emos_id(k, vth, vgsq)
        res.bias_line_vgs, res.bias_line_id = _build_bias_line(min(-1, vth - 1), max(vg, vgsq) + 1, id_bias)

    res.vgsq_v, res.idq_ma = vgsq, idq
    _finalize_common(res, vdd, rd, rs)
    res.vg_v = vg
    res.vs_v = idq * rs
    res.vd_v = vdd - idq * rd
    warnings, sat_limit = _check_emos_region(vgsq, idq, res.vdsq_v, vth)
    if vg <= vth:
        warnings.insert(0, f"VG={vg:.4f} V ไม่มากกว่า VGS(th)={vth:.4f} V อาจไม่เพียงพอเปิดอุปกรณ์")
    res.warnings = warnings
    id_bias_val = (vg - vgsq) / rs if rs != 0 else idq
    res.checks = {"VG_V": vg, "id_from_transfer_mA": idq, "id_from_bias_mA": id_bias_val, "error_mA": idq - id_bias_val, "saturation_limit_v": sat_limit}
    res.ok = True
    res.status = "PASS (ยืนยันเป็น Operating Point ภายใต้สมมติฐานโมเดลที่ตรวจสอบ)" if not warnings else "ไม่ยืนยันเป็น Operating Point ที่ถูกต้อง (ผ่านการคำนวณเชิงตัวเลข แต่ไม่ผ่านเงื่อนไขโมเดล/ช่วงทำงาน)"
    return res


# ---------- EE09: e-MOSFET Feedback Bias (Drain-to-Gate) ----------

def solve_ee09_emos_feedback(k, vth, vdd, rd):
    res = _result_base("e-MOSFET (n-channel)", "EE09")
    res.bias_method = "Drain-to-Gate Feedback Bias"
    res.equations = [
        "Transfer: ID = k * (VGS - VTH)^2  (เมื่อ VGS >= VTH)",
        "Feedback Bias (drain-to-gate, IG~0): VGS = VDS",
        "KVL: VDS = VDD - ID*RD  =>  VGS = VDD - ID*RD",
    ]
    def id_bias(vgs):
        # from VGS = VDD - ID*RD => ID = (VDD - VGS)/RD
        return (vdd - vgs) / rd
    def f(vgs):
        return id_bias(vgs) - emos_id(k, vth, vgs)
    vmin = min(-1.0, vth - 1.0)
    vmax = max(vdd, vth + 1.0)
    vgsq = _bisection(f, vmin, vmax)
    if vgsq is None:
        res.status = "ไม่พบ Physical Root ที่ใช้ได้ (ไม่ยืนยัน Operating Point)"
        res.warnings.append("ไม่สามารถหาจุด Q ที่สมเหตุสมผลได้")
        _finalize_common(res, vdd, rd, 0.0)
        return res
    idq = emos_id(k, vth, vgsq)
    res.vgsq_v, res.idq_ma = vgsq, idq
    # For feedback, VDS = VGS
    _finalize_common(res, vdd, rd, 0.0)
    res.vdsq_v = vdd - idq * rd
    res.vg_v = res.vdsq_v
    res.vs_v = 0.0
    res.vd_v = res.vdsq_v
    # also ensure consistency
    res.bias_line_vgs, res.bias_line_id = _build_bias_line(min(-1, vth - 1), max(vdd, vgsq) + 1, id_bias)
    warnings, sat_limit = _check_emos_region(vgsq, idq, res.vdsq_v, vth)
    # extra check VGS=VDS relation
    if abs(res.vgsq_v - res.vdsq_v) > 1e-3:
        warnings.append(f"ความสัมพันธ์ feedback ไม่สอดคล้อง: VGSQ={res.vgsq_v:.6f} V แต่ VDSQ={res.vdsq_v:.6f} V")
    res.warnings = warnings
    res.checks = {"id_from_transfer_mA": idq, "id_from_bias_mA": id_bias(vgsq), "error_mA": idq - id_bias(vgsq), "saturation_limit_v": sat_limit}
    res.ok = True
    res.status = "PASS (ยืนยันเป็น Operating Point ภายใต้สมมติฐานโมเดลที่ตรวจสอบ)" if not warnings else "ไม่ยืนยันเป็น Operating Point ที่ถูกต้อง (ผ่านการคำนวณเชิงตัวเลข แต่ไม่ผ่านเงื่อนไขโมเดล/ช่วงทำงาน)"
    return res
