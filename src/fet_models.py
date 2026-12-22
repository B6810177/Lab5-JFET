"""
fet_models.py - Transfer characteristic models for N-channel FETs.

Units:
  ID in mA, VGS/VP/VTH in V, k in mA/V^2
"""

from __future__ import annotations

import math


def jfet_id(idss_ma: float, vp_v: float, vgs_v: float) -> float:
    """Shockley equation for N-channel JFET.
    Valid model region: VP <= VGS <= 0. Cutoff for VGS < VP. VGS > 0 is not valid for JFET gate."""
    if vgs_v < vp_v:
        return 0.0
    return idss_ma * (1.0 - vgs_v / vp_v) ** 2


def dmos_id(idss_ma: float, vp_v: float, vgs_v: float) -> float:
    """Shockley equation for N-channel depletion MOSFET.
    VP is negative. VGS can be negative, zero, or positive (depletion/enhancement side of d-MOSFET)."""
    if vgs_v < vp_v:
        return 0.0
    return idss_ma * (1.0 - vgs_v / vp_v) ** 2


def emos_id(k_ma_v2: float, vth_v: float, vgs_v: float) -> float:
    """Square-law model for N-channel enhancement MOSFET."""
    if vgs_v <= vth_v:
        return 0.0
    return k_ma_v2 * (vgs_v - vth_v) ** 2


def transfer_curve(device: str, params: dict, vgs_min: float, vgs_max: float, n: int = 300) -> dict:
    """Generate transfer curve points."""
    if n < 2:
        n = 2
    vgs_list = []
    id_list = []
    step = (vgs_max - vgs_min) / (n - 1)
    for i in range(n):
        vgs = vgs_min + i * step
        if i == n - 1:
            vgs = vgs_max
        id_ma = device_id(device, params, vgs)
        vgs_list.append(vgs)
        id_list.append(id_ma)
    return {"vgs_v": vgs_list, "id_ma": id_list}


def device_id(device: str, params: dict, vgs_v: float) -> float:
    device = device.lower()
    if device in ("jfet", "dmos", "d-mosfet", "dmosfet"):
        return dmos_id(params["IDSS_mA"], params["VP_V"], vgs_v) if device != "jfet" else jfet_id(params["IDSS_mA"], params["VP_V"], vgs_v)
    if device in ("emos", "e-mosfet", "emosfet"):
        return emos_id(params["k_mA_V2"], params["VTH_V"], vgs_v)
    raise ValueError(f"Unknown device: {device}")


def device_id_safe(device: str, params: dict, vgs_v: float) -> float:
    """Like device_id but clamps NaN/inf."""
    v = device_id(device, params, vgs_v)
    if not math.isfinite(v):
        return 0.0
    return max(0.0, v)
