"""CLI ของ JFET Analyzer — ตารางผลลัพธ์ + กราฟ Transfer Curve

Usage:
    python src/cli.py --idss 8mA --vp -4V --vdd 15V --rd 2k --rs 1k
    python src/cli.py --idss 8mA --vp -4V --vdd 15V --rd 2k --rs 1k --no-plot

ทุกอินพุตแปลงเป็น SI ที่ชั้นนี้ (ผ่าน units.parse_quantity) แล้วส่งต่อให้
jfet_model/self_bias ซึ่งไม่รู้จักหน่วยอื่นเลย
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from jfet_model import transfer_curve, transfer_current
from self_bias import solve_bias
from units import format_value, parse_quantity

DEFAULT_PLOT = "outputs/transfer_curve.png"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jfet-analyzer",
        description=(
            "คำนวณ Transfer Characteristic และ DC Bias Q-point ของ N-channel JFET "
            "(Self-Bias เมื่อ VGG = 0)"
        ),
        epilog="ตัวอย่าง: --idss 8mA --vp -4V --vdd 15V --rd 2k --rs 1k",
    )
    parser.add_argument("--idss", default="8mA", help="IDSS เช่น 8mA, 8000uA, 0.008A")
    parser.add_argument("--vp", default="-4V", help="VP (< 0) เช่น -4V, -4000mV")
    parser.add_argument("--vdd", default="15V", help="VDD (> 0)")
    parser.add_argument("--rd", default="2k", help="RD (Ω/kΩ/MΩ) เช่น 2k, 2000ohm")
    parser.add_argument("--rs", default="1k", help="RS (Ω/kΩ/MΩ), 0 ได้")
    parser.add_argument("--rg", default="1M", help="RG (ไม่ใช้คำนวณ เพราะ IG ≈ 0)")
    parser.add_argument("--vgg", default="0", help="Gate supply (≤ 0), 0 = Self-Bias")
    parser.add_argument("--vgs", default=None, help="ถาม ID ที่ VGS หนึ่งค่า (โหมด Transfer)")
    parser.add_argument("--step", default="0.1", help="ระยะห่างจุดกราฟ (V), ค่าเริ่มต้น 0.1")
    parser.add_argument("--output", default=DEFAULT_PLOT, help="path ของไฟล์ PNG")
    parser.add_argument("--no-plot", action="store_true", help="ไม่สร้างไฟล์กราฟ")
    return parser


def _quantity(text: str, name: str, kind: str, default_unit: str) -> float:
    try:
        return parse_quantity(text, kind, default_unit)
    except ValueError as exc:
        raise ValueError(f"{name}: {exc}") from None


def _read_inputs(args: argparse.Namespace) -> dict[str, float]:
    return {
        "idss": _quantity(args.idss, "IDSS", "current", "mA"),
        "vp": _quantity(args.vp, "VP", "voltage", "V"),
        "vdd": _quantity(args.vdd, "VDD", "voltage", "V"),
        "rd": _quantity(args.rd, "RD", "resistance", "k"),
        "rs": _quantity(args.rs, "RS", "resistance", "k"),
        "rg": _quantity(args.rg, "RG", "resistance", "k"),
        "vgg": _quantity(args.vgg, "VGG", "voltage", "V"),
        "step": _quantity(args.step, "step", "voltage", "V"),
    }


def _pass_label(value: float) -> str:
    return "PASS" if abs(value) <= 1e-9 else "FAIL"


def print_report(qpoint, params: dict[str, float], sample_count: int, plot_path):
    line = "=" * 66
    print("JFET Analyzer — Transfer & Self-Bias (Lab 05)")
    print(line)
    print("Inputs (ค่า SI ใช้คำนวณ, ค่าในวงเล็บคือหน่วยที่อ่านง่าย)")
    print(f"  IDSS = {format_value(params['idss'], 'current')}"
          f"  ({params['idss']:.3e} A)")
    print(f"  VP   = {format_value(params['vp'], 'voltage')}")
    print(f"  VDD  = {format_value(params['vdd'], 'voltage')}")
    print(f"  RD   = {format_value(params['rd'], 'resistance')}"
          f"  ({params['rd']:.1f} Ω)")
    print(f"  RS   = {format_value(params['rs'], 'resistance')}"
          f"  ({params['rs']:.1f} Ω)")
    print(f"  RG   = {format_value(params['rg'], 'resistance')}"
          f"  ({params['rg']:.1f} Ω) (ไม่ถูกใช้คำนวณ เพราะ IG ≈ 0)")
    mode = "Self-Bias (VG = 0)" if params["vgg"] == 0 else "Gate Bias"
    print(f"  VGG  = {format_value(params['vgg'], 'voltage')}  → {mode}")
    print()

    print("Q-point")
    print(f"  IDQ  = {format_value(qpoint.idq, 'current')}"
          f"  ({qpoint.idq:.3e} A)")
    print(f"  VGSQ = {format_value(qpoint.vgsq, 'voltage')}"
          f"  ({qpoint.vgsq * 1e3:.3f} mV)")
    print(f"  VDSQ = {format_value(qpoint.vdsq, 'voltage')}")
    print(f"  VG   = {format_value(qpoint.vg, 'voltage')}")
    print(f"  VD   = {format_value(qpoint.vd, 'voltage')}")
    print(f"  VS   = {format_value(qpoint.vs, 'voltage')}")
    print(f"  VDS(sat,min) = VGSQ - VP = "
          f"{format_value(qpoint.vds_sat_min, 'voltage')}")
    print(f"  Region: {qpoint.region}")
    print()

    print("Verification (แทนค่ากลับในสมการ — ตรวจเชิงตัวเลขเท่านั้น ไม่ได้ยืนยันย่านการทำงาน)")
    print(f"  Shockley residual: {qpoint.res_shockley:.3e} A → "
          f"{_pass_label(qpoint.res_shockley)}")
    print(f"  Bias residual    : {qpoint.res_bias:.3e} V → "
          f"{_pass_label(qpoint.res_bias)}")
    print()

    if qpoint.id_ohmic is not None and qpoint.vds_ohmic is not None:
        print("ค่าอ้างอิงย่าน Ohmic (นอกแบบจำลอง — เพื่อเทียบเท่านั้น)")
        print(f"  ID  = {format_value(qpoint.id_ohmic, 'current')}")
        print(f"  VDS = {format_value(qpoint.vds_ohmic, 'voltage')}")
        print()

    print("Warnings")
    if qpoint.warnings:
        for warning in qpoint.warnings:
            print(f"  WARNING: {warning}")
    else:
        print("  (ไม่มี)")
    print()

    print("Transfer curve")
    print(f"  samples = {sample_count} จุด (VP → 0 V, step "
          f"{params['step']:.2f} V)")
    if plot_path is not None:
        print(f"  plot    = {plot_path}")


def print_transfer_point(params: dict[str, float], vgs: float) -> None:
    current = transfer_current(params["idss"], params["vp"], vgs)
    print()
    print("Transfer point")
    print(f"  VGS = {format_value(vgs, 'voltage')}"
          f"  →  ID = {format_value(current, 'current')}")


def plot_transfer_curve(points, qpoint, params, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 5), dpi=150)

    vgs_values = [point[0] for point in points]
    id_values = [point[1] * 1e3 for point in points]
    ax.plot(vgs_values, id_values, linewidth=2.2,
            label="Transfer curve  ID = IDSS(1 - VGS/VP)^2")

    idss_ma = params["idss"] * 1e3
    vgg = params["vgg"]
    rs_kohm = params["rs"] / 1e3
    vp_value = params["vp"]

    # Bias line VGS = VGG - ID*RS, clipped to the model domain VP..0 V.
    # Without clipping, a large RS (e.g. 1 MΩ) stretches the x-axis to -8000 V.
    if rs_kohm == 0.0:
        bias_x = [vgg, vgg] if vp_value <= vgg <= 0.0 else []
        bias_y = [0.0, idss_ma]
    elif vgg >= vp_value:
        end_id = min(idss_ma, (vgg - vp_value) / rs_kohm)
        bias_x = [vgg, vgg - end_id * rs_kohm]
        bias_y = [0.0, end_id]
    else:
        bias_x = []
    if bias_x:
        ax.plot(bias_x, bias_y, "--", linewidth=1.6,
                label=f"Bias line  VGS = {vgg:.2f} - ID*RS")

    ax.plot([qpoint.vgsq], [qpoint.idq * 1e3], "o", markersize=9,
            color="#c0392b", label="Q-point")
    ax.axvline(params["vp"], color="#7f8c8d", linestyle=":", linewidth=1.2,
               label=f"VP = {params['vp']:.2f} V (pinch-off)")

    ax.set_xlabel("VGS (V)")
    ax.set_ylabel("ID (mA)")
    ax.set_title(
        f"N-channel JFET transfer characteristic  "
        f"(IDSS = {params['idss'] * 1e3:.2f} mA, VP = {params['vp']:.2f} V)"
    )
    ax.grid(True, alpha=0.3)
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.13),
        ncol=2,
        fontsize=9,
        frameon=False,
        title=(
            f"Q-point:  VGSQ = {qpoint.vgsq:.3f} V,  IDQ = {qpoint.idq * 1e3:.3f} mA,  "
            f"VDSQ = {qpoint.vdsq:.3f} V  ·  {qpoint.region}"
        ),
        title_fontsize=9,
    )
    x_low = min(vp_value, qpoint.vgsq)
    x_high = max(0.0, qpoint.vgsq)
    x_span = x_high - x_low or 1.0
    ax.set_xlim(x_low - 0.04 * x_span, x_high + 0.04 * x_span)
    ax.margins(y=0.08)
    fig.tight_layout()

    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        params = _read_inputs(args)
        qpoint = solve_bias(
            params["vdd"], params["rd"], params["rs"],
            params["vgg"], params["idss"], params["vp"],
            rg_ohm=params["rg"],
        )
        points = transfer_curve(params["idss"], params["vp"], params["step"])
        vgs_query = (
            _quantity(args.vgs, "VGS", "voltage", "V") if args.vgs is not None else None
        )
        if vgs_query is not None:
            transfer_current(params["idss"], params["vp"], vgs_query)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    plot_path = None if args.no_plot else Path(args.output)
    if plot_path is not None:
        plot_transfer_curve(points, qpoint, params, plot_path)

    print_report(qpoint, params, len(points), plot_path)
    if vgs_query is not None:
        print_transfer_point(params, vgs_query)
    return 0


def _configure_console() -> None:
    """ให้ Windows console แสดงภาษาไทยได้ (UTF-8) โดยไม่ crash บน pipe"""
    try:
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        pass


if __name__ == "__main__":
    _configure_console()
    sys.exit(main())
