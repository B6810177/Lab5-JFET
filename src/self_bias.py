"""
self_bias.py - N-channel JFET self-bias DC analysis.

Units convention (locked):
- current: mA
- voltage: V
- resistance: kOhm
(mA * kOhm = V)
"""

from __future__ import annotations

from jfet_model import shockley_id, validate_transfer_params


def validate_circuit_params(vdd_v: float, rd_kohm: float, rs_kohm: float) -> None:
    """Validate self-bias circuit parameters.

    Inputs:
        vdd_v: supply voltage in V (must be > 0)
        rd_kohm: drain resistor in kOhm (must be >= 0)
        rs_kohm: source resistor in kOhm (must be > 0 for self-bias)

    Output:
        None (raises ValueError if invalid)
    """
    if vdd_v <= 0:
        raise ValueError("VDD must be > 0 V")
    if rd_kohm < 0:
        raise ValueError("RD must be >= 0 kOhm")
    if rs_kohm <= 0:
        raise ValueError("RS must be > 0 kOhm for self-bias")


def _solve_vgs_bisection(idss_ma: float, vp_v: float, rs_kohm: float,
                         tol_v: float = 1e-9, max_iter: int = 200) -> float:
    """Solve VGS = -ID(VGS)*RS for VP <= VGS <= 0 using bisection.

    Inputs:
        idss_ma: IDSS in mA
        vp_v: VP/VGS(off) in V (negative)
        rs_kohm: RS in kOhm
        tol_v: voltage tolerance in V
        max_iter: max iterations

    Output:
        VGSQ in V (physically valid root in [VP, 0])

    Notes:
        f(VGS) = VGS + ID(VGS)*RS = 0
        Bisection is used because it is stable and easy to explain.
    """
    def f(vgs_v: float) -> float:
        id_ma = shockley_id(idss_ma, vgs_v, vp_v)
        return vgs_v + id_ma * rs_kohm  # V + mA*kOhm = V

    low = vp_v
    high = 0.0
    f_low = f(low)      # at VP, ID=0 -> f = VP < 0 (for valid VP)
    f_high = f(high)    # at 0, f = IDSS*RS > 0

    # If sign condition is not satisfied, still try to detect exact/edge cases.
    if abs(f_low) <= tol_v:
        return low
    if abs(f_high) <= tol_v:
        return high
    if f_low * f_high > 0:
        raise ValueError("No sign change found in [VP, 0]; cannot solve Q-point reliably")

    for _ in range(max_iter):
        mid = (low + high) / 2
        f_mid = f(mid)
        if abs(f_mid) <= tol_v or (high - low) / 2 <= tol_v:
            return mid
        if f_low * f_mid < 0:
            high = mid
            f_high = f_mid
        else:
            low = mid
            f_low = f_mid

    return (low + high) / 2


def calculate_self_bias_q_point(idss_ma: float, vp_v: float, vdd_v: float,
                                rd_kohm: float, rs_kohm: float) -> dict:
    """Calculate N-channel JFET self-bias Q-point.

    Inputs:
        idss_ma: IDSS in mA
        vp_v: VP/VGS(off) in V (negative)
        vdd_v: VDD in V
        rd_kohm: RD in kOhm
        rs_kohm: RS in kOhm

    Output (dict):
        vgsq_v (V), idq_ma (mA), vdsq_v (V),
        status (str), warnings (list[str]),
        checks (dict) substitution-check errors
    """
    validate_transfer_params(idss_ma, vp_v)
    validate_circuit_params(vdd_v, rd_kohm, rs_kohm)

    warnings: list[str] = []

    # Solve for physically valid root in [VP, 0]
    vgsq_v = _solve_vgs_bisection(idss_ma, vp_v, rs_kohm)

    # Self-bias relation: VGS = -ID*RS  => ID = -VGS/RS
    idq_from_bias_ma = -vgsq_v / rs_kohm
    idq_from_shockley_ma = shockley_id(idss_ma, vgsq_v, vp_v)
    idq_ma = idq_from_shockley_ma

    # DC load relation (mA*kOhm = V)
    vdsq_v = vdd_v - idq_ma * (rd_kohm + rs_kohm)

    # Substitution checks (verification)
    err_id_ma = idq_from_shockley_ma - idq_from_bias_ma
    err_vgs_v = vgsq_v - (-idq_ma * rs_kohm)

    # Physical/model checks
    in_vgs_range = (vp_v <= vgsq_v <= 0)
    saturation_limit_v = vgsq_v - vp_v  # VDS >= VGS - VP
    saturation_ok = vdsq_v >= saturation_limit_v

    if not in_vgs_range:
        warnings.append(
            f"VGSQ ({vgsq_v:.6f} V) อยู่นอกช่วงที่โมเดล Shockley ใช้ได้ ({vp_v} V ถึง 0 V)"
        )
    if not saturation_ok:
        warnings.append(
            "VDSQ ไม่ผ่านเงื่อนไข saturation โดยประมาณ (VDS >= VGS - VP) "
            f"เพราะ VDSQ={vdsq_v:.6f} V < {saturation_limit_v:.6f} V; แบบจำลองนี้อาจไม่ครอบคลุมกรณีนี้"
        )

    if warnings:
        status = "ผ่านการคำนวณ แต่ไม่ผ่านการตรวจเงื่อนไขโมเดล"
    else:
        status = "PASS (อยู่ในช่วงสมมติฐานของโมเดลที่ใช้)"

    return {
        "vgsq_v": vgsq_v,
        "idq_ma": idq_ma,
        "vdsq_v": vdsq_v,
        "status": status,
        "warnings": warnings,
        "checks": {
            "id_from_shockley_ma": idq_from_shockley_ma,
            "id_from_bias_ma": idq_from_bias_ma,
            "id_error_ma": err_id_ma,
            "vgs_error_v": err_vgs_v,
            "saturation_limit_v": saturation_limit_v,
        },
    }
