"""
main.py - JFET Analyzer (N-channel, Self-Bias) CLI

Style: red + cute (tim) on terminal output.
Units: mA, V, kOhm (locked).
"""

from __future__ import annotations

import os
import sys

# Avoid UnicodeEncodeError on Windows consoles (cp874/cp1252 etc.)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# Make src importable when running from project root
THIS_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(THIS_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from jfet_model import generate_transfer_curve, shockley_id, validate_transfer_params  # noqa: E402
from self_bias import calculate_self_bias_q_point, validate_circuit_params  # noqa: E402


# ----- cute red terminal style -----
RESET = "\033[0m"
RED = "\033[91m"
BRIGHT_RED = "\033[1;91m"
PINK = "\033[95m"
YELLOW = "\033[93m"


def c(text: str, color: str) -> str:
    return f"{color}{text}{RESET}"


def banner() -> None:
    line = "♥" * 52
    print(c(line, RED))
    print(c("  (｡>﹏<｡)  JFET Analyzer น่ารักๆ สีแดง  (｡•̀ᴗ-)✧", BRIGHT_RED))
    print(c("  N-channel JFET: Transfer Curve + Self-Bias Q-point", PINK))
    print(c(line, RED))


def info(msg: str) -> None:
    print(c(f"➤ {msg}", PINK))


def warn(msg: str) -> None:
    print(c(f"⚠ {msg}", YELLOW))


def bad_input() -> None:
    # Required message by spec
    print(c("โปรดใส่คำตอบใหม่", BRIGHT_RED))


def get_float_input(prompt: str, validate_fn) -> float:
    """Prompt until a valid float is entered.

    Inputs:
        prompt: text shown to user
        validate_fn: function(value) -> None, raises ValueError if invalid

    Output:
        valid float
    """
    while True:
        raw = input(c(prompt, RED)).strip()
        try:
            value = float(raw)
            validate_fn(value)
            return value
        except Exception:
            bad_input()


def ask_yes_no(prompt: str, default_yes: bool = False) -> bool:
    suffix = " [Y/n]: " if default_yes else " [y/N]: "
    while True:
        ans = input(c(prompt + suffix, RED)).strip().lower()
        if not ans:
            return default_yes
        if ans in ("y", "yes"):
            return True
        if ans in ("n", "no"):
            return False
        bad_input()


def plot_transfer_and_qpoint(curve: dict, q_point: dict | None, idss_ma: float, vp_v: float,
                               save_path: str | None = None) -> str | None:
    """Plot transfer curve and optional Q-point using matplotlib.

    Inputs:
        curve: dict with vgs_v/id_ma lists
        q_point: optional dict with vgsq_v/idq_ma/rs_kohm
        idss_ma, vp_v: parameters for labels
        save_path: optional PNG path to save

    Output:
        saved file path (if saved), else None
    """
    import matplotlib.pyplot as plt

    vgs = curve["vgs_v"]
    id_ma = curve["id_ma"]

    plt.figure(figsize=(8, 5))
    plt.plot(vgs, id_ma, color="red", linewidth=2.2, label="Shockley Transfer Curve")
    plt.axhline(0, color="#aa7777", linewidth=0.8)
    plt.axvline(0, color="#aa7777", linewidth=0.8)

    # Mark IDSS at VGS=0
    plt.scatter([0], [idss_ma], color="#cc0000", zorder=4)
    plt.text(0.05, idss_ma, f"IDSS={idss_ma:g} mA", color="#cc0000")

    if q_point is not None:
        vgsq = q_point["vgsq_v"]
        idq = q_point["idq_ma"]
        plt.scatter([vgsq], [idq], color="#ff1744", s=70, zorder=5, label="Q-point (Self-Bias)")
        plt.annotate(
            f"Q-point\nVGSQ={vgsq:.4f} V\nIDQ={idq:.4f} mA",
            xy=(vgsq, idq),
            xytext=(min(vgsq + 0.3, -0.2), max(idq - 1.0, 0.1)),
            arrowprops=dict(arrowstyle="->", color="#cc0000"),
            color="#990000",
            bbox=dict(boxstyle="round,pad=0.3", fc="#fff5f5", ec="#cc0000"),
        )

        # Plot self-bias load line: VGS = -ID*RS => ID = -VGS/RS
        rs_kohm = q_point.get("rs_kohm", 0)
        if rs_kohm > 0:
            id_at_vp = -vp_v / rs_kohm
            plt.plot([vp_v, 0], [id_at_vp, 0], linestyle="--", color="#ff6b6b", linewidth=1.5,
                     label="Self-bias line (VGS=-ID*RS)")

    plt.title("N-channel JFET Transfer Curve (Cute Red Mode)", color="#b30000")
    plt.xlabel("VGS (V)")
    plt.ylabel("ID (mA)")
    plt.grid(True, alpha=0.25)
    plt.legend()
    plt.tight_layout()

    saved = None
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        plt.savefig(save_path, dpi=150)
        saved = save_path
        print(c(f"บันทึกกราฟไว้ที่: {saved}", PINK))

    # Show window when interactive backend is available
    try:
        backend = plt.get_backend().lower()
    except Exception:
        backend = ""
    if "agg" not in backend:
        plt.show()
    else:
        plt.close()
    return saved


def display_transfer_only(idss_ma: float, vp_v: float) -> dict:
    """Compute and display transfer-curve summary."""
    curve = generate_transfer_curve(idss_ma, vp_v, num_points=200)
    id_at_0 = shockley_id(idss_ma, 0.0, vp_v)
    id_at_vp = shockley_id(idss_ma, vp_v, vp_v)

    print(c("\n┌─ ผลลัพธ์ Transfer Curve (ติ๋มๆ) ─┐", BRIGHT_RED))
    print(c(f"  IDSS = {idss_ma:g} mA,  VP = {vp_v:g} V", RED))
    print(c(f"  ช่วงกราฟ: VGS = {vp_v:g} V ถึง 0 V", RED))
    print(c(f"  ที่ VGS = 0 V   -> ID = {id_at_0:.6f} mA (ควรเท่ากับ IDSS)", RED))
    print(c(f"  ที่ VGS = VP    -> ID = {id_at_vp:.6f} mA (cutoff)", RED))
    print(c("└──────────────────────────────────┘", BRIGHT_RED))
    return curve


def display_q_point(result: dict, idss_ma: float, vp_v: float, vdd_v: float, rd_kohm: float, rs_kohm: float) -> None:
    """Display Q-point, verification, and model status."""
    checks = result["checks"]
    print(c("\n┌─ ผลลัพธ์ Self-Bias Q-point (น่ารักแต่จริงจัง) ─┐", BRIGHT_RED))
    print(c(f"  อินพุต: IDSS={idss_ma:g} mA, VP={vp_v:g} V, VDD={vdd_v:g} V, RD={rd_kohm:g} kOhm, RS={rs_kohm:g} kOhm", RED))
    print(c(f"  VGSQ = {result['vgsq_v']:.6f} V", RED))
    print(c(f"  IDQ  = {result['idq_ma']:.6f} mA", RED))
    print(c(f"  VDSQ = {result['vdsq_v']:.6f} V", RED))
    print(c("  --- ตรวจสอบย้อนกลับ (substitution check) ---", PINK))
    print(c(f"  ID จาก Shockley(VGSQ) = {checks['id_from_shockley_ma']:.9f} mA", RED))
    print(c(f"  ID จาก bias (-VGSQ/RS)= {checks['id_from_bias_ma']:.9f} mA", RED))
    print(c(f"  error(ID)  = {checks['id_error_ma']:.3e} mA", RED))
    print(c(f"  error(VGS) = {checks['vgs_error_v']:.3e} V", RED))
    print(c("  --- สถานะโมเดล ---", PINK))
    status = result["status"]
    if result["warnings"]:
        warn(f"สถานะ: {status}")
        for w in result["warnings"]:
            warn(w)
    else:
        print(c(f"  สถานะ: {status} ✓", BRIGHT_RED))
    print(c("└──────────────────────────────────────────────────┘", BRIGHT_RED))

    print(c("\nหมายเหตุข้อจำกัดโมเดล (สั้นๆ): ใช้ Shockley equation แบบ ideal, สมมติ DC และช่วง saturation; "
            "ถ้าเงื่อนไขไม่ผ่านจะเตือนแต่ยังแสดงค่าที่คำนวณได้ (ตามทางเลือก C).", PINK))


def main() -> None:
    banner()
    info("โหมดป้อนค่า (CLI) — หน่วยล็อก: IDSS(mA), VP(V), VDD(V), RD(kOhm), RS(kOhm)")
    info("ถ้าใส่ค่าผิด ระบบจะบอก 'โปรดใส่คำตอบใหม่' ให้น่ารักๆ แต่จริงจังนะ")

    # --- Transfer inputs (Step 5) ---
    print(c("\n[STEP 5] ใส่ค่าหลักสำหรับ Transfer Curve", BRIGHT_RED))
    idss_ma = get_float_input("ใส่ IDSS (mA) > 0 : ", lambda v: (_ for _ in ()).throw(ValueError()) if v <= 0 else None)
    vp_v = get_float_input("ใส่ VP/VGS(off) (V) < 0 : ", lambda v: (_ for _ in ()).throw(ValueError()) if v >= 0 else None)

    # Validate together
    while True:
        try:
            validate_transfer_params(idss_ma, vp_v)
            break
        except Exception:
            bad_input()
            idss_ma = get_float_input("ใส่ IDSS (mA) > 0 : ", lambda v: (_ for _ in ()).throw(ValueError()) if v <= 0 else None)
            vp_v = get_float_input("ใส่ VP/VGS(off) (V) < 0 : ", lambda v: (_ for _ in ()).throw(ValueError()) if v >= 0 else None)

    curve = display_transfer_only(idss_ma, vp_v)

    # --- Self-bias inputs (Step 6) ---
    q_point = None
    if ask_yes_no("\nอยากคำนวณ Self-Bias Q-point ต่อไหมน้า?", default_yes=True):
        print(c("\n[STEP 6] ใส่ค่าวงจร Self-Bias", BRIGHT_RED))
        vdd_v = get_float_input("ใส่ VDD (V) > 0 : ", lambda v: (_ for _ in ()).throw(ValueError()) if v <= 0 else None)
        rd_kohm = get_float_input("ใส่ RD (kOhm) >= 0 : ", lambda v: (_ for _ in ()).throw(ValueError()) if v < 0 else None)
        rs_kohm = get_float_input("ใส่ RS (kOhm) > 0 : ", lambda v: (_ for _ in ()).throw(ValueError()) if v <= 0 else None)

        while True:
            try:
                validate_circuit_params(vdd_v, rd_kohm, rs_kohm)
                q_point = calculate_self_bias_q_point(idss_ma, vp_v, vdd_v, rd_kohm, rs_kohm)
                q_point["rs_kohm"] = rs_kohm
                break
            except Exception:
                bad_input()
                vdd_v = get_float_input("ใส่ VDD (V) > 0 : ", lambda v: (_ for _ in ()).throw(ValueError()) if v <= 0 else None)
                rd_kohm = get_float_input("ใส่ RD (kOhm) >= 0 : ", lambda v: (_ for _ in ()).throw(ValueError()) if v < 0 else None)
                rs_kohm = get_float_input("ใส่ RS (kOhm) > 0 : ", lambda v: (_ for _ in ()).throw(ValueError()) if v <= 0 else None)

        display_q_point(q_point, idss_ma, vp_v, vdd_v, rd_kohm, rs_kohm)

    # Plot (graph is normal matplotlib; styled red/cute)
    print(c("\nกำลังเปิดกราฟ matplotlib (โทนแดงติ๋มๆ)...", PINK))
    out_png = os.path.join(THIS_DIR, "outputs", "transfer_curve.png")
    plot_transfer_and_qpoint(curve, q_point, idss_ma, vp_v, save_path=out_png)
    print(c("เสร็จแล้วจ้า~ (｡•̀ᴗ-)✧", BRIGHT_RED))


if __name__ == "__main__":
    main()
