"""
jfet_model.py - JFET transfer characteristic model (N-channel).

Units convention (locked):
- current: mA
- voltage: V
- resistance: kOhm
"""

from __future__ import annotations


def validate_transfer_params(idss_ma: float, vp_v: float) -> None:
    """Validate parameters for N-channel JFET transfer model.

    Inputs:
        idss_ma: IDSS in mA (must be > 0)
        vp_v: VP/VGS(off) in V (must be < 0 for N-channel)

    Output:
        None (raises ValueError if invalid)
    """
    if idss_ma <= 0:
        raise ValueError("IDSS must be > 0 mA")
    if vp_v >= 0:
        raise ValueError("VP (VGS(off)) must be < 0 V for N-channel JFET")


def shockley_id(idss_ma: float, vgs_v: float, vp_v: float) -> float:
    """Calculate drain current using Shockley equation.

    Inputs:
        idss_ma: IDSS in mA
        vgs_v: VGS in V
        vp_v: VP/VGS(off) in V (negative for N-channel)

    Output:
        ID in mA

    Model:
        ID = IDSS * (1 - VGS/VP)^2 for VP <= VGS <= 0
        ID = 0 for VGS <= VP (cutoff)
        VGS > 0 is invalid for this N-channel JFET model use.
    """
    validate_transfer_params(idss_ma, vp_v)

    if vgs_v > 0:
        raise ValueError("VGS must be <= 0 V for this N-channel JFET model")
    if vgs_v <= vp_v:
        return 0.0

    # Shockley equation (units: mA because IDSS is mA)
    id_ma = idss_ma * (1 - (vgs_v / vp_v)) ** 2
    return id_ma


def generate_transfer_curve(idss_ma: float, vp_v: float, num_points: int = 200) -> dict:
    """Generate transfer curve data points using a loop.

    Inputs:
        idss_ma: IDSS in mA
        vp_v: VP/VGS(off) in V
        num_points: number of sample points from VP to 0 V

    Output:
        dict with:
            "vgs_v": list[float] of VGS values in V
            "id_ma": list[float] of ID values in mA
    """
    validate_transfer_params(idss_ma, vp_v)
    if num_points < 2:
        raise ValueError("num_points must be >= 2")

    vgs_values: list[float] = []
    id_values: list[float] = []

    # Loop to generate VGS values from VP to 0 V (inclusive)
    step = (0 - vp_v) / (num_points - 1)
    for i in range(num_points):
        vgs_v = vp_v + i * step
        # Clamp tiny floating-point drift at the end to exactly 0.0 V
        if i == num_points - 1:
            vgs_v = 0.0
        id_ma = shockley_id(idss_ma, vgs_v, vp_v)
        vgs_values.append(vgs_v)
        id_values.append(id_ma)

    return {"vgs_v": vgs_values, "id_ma": id_values}
