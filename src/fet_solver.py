"""Lab 06 FET Bias & Q-Point solver (N-channel DC).

Supports JFET, depletion MOSFET, enhancement MOSFET with:
  - fixed bias
  - self bias
  - voltage divider bias
  - drain-to-gate feedback bias (e-MOSFET)

All calculations are SI internally (A, V, ohm). The UI/CLI convert units.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

SATURATION = "SATURATION"
OHMIC = "OHMIC"
CUTOFF = "CUTOFF"
INVALID = "INVALID"

_RESIDUAL_TOL = 1e-9
_NEAR_CUTOFF_RATIO = 0.01


@dataclass
class FetResult:
    device: str
    bias: str
    case_id: str
    idq: float
    vgsq: float
    vdsq: float
    vg: float
    vs: float
    vd: float
    region: str
    warnings: list[str] = field(default_factory=list)
    res_device: float = 0.0
    res_bias: float = 0.0
    vds_boundary: float = 0.0
    boundary_label: str = "VDS(sat,min)"
    model_valid: bool = True
    # graph helpers
    transfer_label: str = "Shockley"
    idss: float = 0.0
    vp: float = 0.0
    vt: float = 0.0
    k: float = 0.0
    vdd: float = 0.0
    rd: float = 0.0
    rs: float = 0.0
    r1: float = 0.0
    r2: float = 0.0
    rg: float = 0.0
    vgg: float = 0.0


CASES = {
    "EE01": {"device": "jfet", "bias": "fixed", "label": "JFET Fixed Bias"},
    "EE02": {"device": "jfet", "bias": "self", "label": "JFET Self-Bias"},
    "EE03": {"device": "jfet", "bias": "divider", "label": "JFET Voltage-Divider Bias"},
    "EE04": {"device": "dmos", "bias": "fixed", "label": "d-MOSFET Fixed Bias"},
    "EE05": {"device": "dmos", "bias": "self", "label": "d-MOSFET Self-Bias"},
    "EE06": {"device": "dmos", "bias": "divider", "label": "d-MOSFET Voltage-Divider Bias"},
    "EE07": {"device": "emos", "bias": "fixed", "label": "e-MOSFET Fixed Bias"},
    "EE08": {"device": "emos", "bias": "divider", "label": "e-MOSFET Voltage-Divider Bias"},
    "EE09": {"device": "emos", "bias": "feedback", "label": "e-MOSFET Drain Feedback Bias"},
}

DEVICE_LABEL = {"jfet": "JFET (N-channel)", "dmos": "d-MOSFET (N-channel)", "emos": "e-MOSFET (N-channel)"}
BIAS_LABEL = {
    "fixed": "Fixed Bias",
    "self": "Self-Bias",
    "divider": "Voltage-Divider Bias",
    "feedback": "Drain-to-Gate Feedback Bias",
}


def _num(name: str, value: object, unit: str) -> float:
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} ต้องเป็นจำนวนจริง (ได้รับ {value!r})")
    return float(value)


def _require_positive(name: str, value: float, unit: str) -> None:
    if value <= 0:
        raise ValueError(f"{name} ต้องมากกว่า 0 (ได้รับ {value!r} {unit})")


def _require_non_negative(name: str, value: float, unit: str) -> None:
    if value < 0:
        raise ValueError(f"{name} ต้องไม่ติดลบ (ได้รับ {value!r} {unit})")


def _require_negative(name: str, value: float, unit: str) -> None:
    if value >= 0:
        raise ValueError(f"{name} ต้องน้อยกว่า 0 (ได้รับ {value!r} {unit})")


def shockley_id(idss: float, vp: float, vgs: float, *, allow_positive_vgs: bool) -> float:
    """Shockley transfer for JFET/d-MOSFET (piecewise)."""
    _require_positive("IDSS", idss, "A")
    _require_negative("VP", vp, "V")
    if not math.isfinite(vgs):
        raise ValueError(f"VGS ต้องเป็นจำนวนจริง (ได้รับ {vgs!r})")
    if not allow_positive_vgs and vgs > 0:
        # JFET gate would be forward-biased; Shockley model not valid.
        # Return a large number so solvers move away, but don't crash during search.
        # Final result is validated separately.
        return float("inf")
    if vgs <= vp:
        return 0.0
    return idss * (1.0 - vgs / vp) ** 2


def emos_id(k: float, vt: float, vgs: float) -> float:
    """Square-law transfer for enhancement MOSFET."""
    _require_positive("K", k, "A/V^2")
    if not math.isfinite(vt):
        raise ValueError(f"VT ต้องเป็นจำนวนจริง (ได้รับ {vt!r})")
    if not math.isfinite(vgs):
        raise ValueError(f"VGS ต้องเป็นจำนวนจริง (ได้รับ {vgs!r})")
    if vgs <= vt:
        return 0.0
    return k * (vgs - vt) ** 2


def _gate_voltage(vdd: float, vgg: float, r1: float, r2: float, bias: str) -> float:
    if bias == "divider":
        if r1 + r2 <= 0:
            raise ValueError("R1 + R2 ต้องมากกว่า 0 สำหรับ Voltage-Divider Bias")
        return vdd * r2 / (r1 + r2)
    if bias == "self":
        return 0.0
    if bias == "fixed":
        return vgg
    # feedback: gate follows drain through RG (computed later)
    return 0.0


def _solve_shockley(
    *, idss: float, vp: float, vdd: float, rd: float, rs: float, vg: float,
    allow_positive_vgs: bool,
) -> float:
    # f(ID) = ID - IDSS*(1 - (VG-ID*RS)/VP)^2 on conduction region, piecewise.
    def device(id_a: float) -> float:
        vgs = vg - id_a * rs
        return shockley_id(idss, vp, vgs, allow_positive_vgs=allow_positive_vgs)

    def f(id_a: float) -> float:
        return id_a - device(id_a)

    lo, hi = 0.0, max(idss * 4.0, idss + abs(vdd) / max(rd + rs, 1.0))
    # For JFET, VGS must not be positive: require ID >= VG/RS when RS>0.
    if not allow_positive_vgs:
        if rs > 0 and vg > 0:
            lo = max(lo, vg / rs)  # minimum ID to keep VGS <= 0
        elif rs == 0 and vg > 0:
            # fixed bias JFET with positive VG is invalid; no Shockley solution.
            return 0.0
    # also ensure upper bound covers positive-VGS depletion cases: ID can exceed IDSS.
    if allow_positive_vgs:
        drain_limit = vdd / (rd + rs) if (rd + rs) > 0 else hi
        hi = max(hi, drain_limit + abs(idss), idss * 10.0)
    hi = max(hi, lo + 1e-12)
    f_lo = f(lo)
    f_hi = f(hi)
    # if lo was raised (VG>0, JFET) and f(lo) > 0, solution is between 0 and lo but would mean VGS>0.
    if f_lo > 0:
        # try from 0 to lo to detect impossible-without-forward-bias case
        return lo if lo > 0 else 0.0
    if f_lo == 0:
        return lo
    # If still negative at hi (unusual), expand a bit.
    expand = 0
    while f_hi < 0 and expand < 60:
        hi *= 2.0
        f_hi = f(hi)
        expand += 1
    if f_hi < 0:
        return hi
    for _ in range(240):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def _solve_emos_fixed_or_divider(*, k: float, vt: float, vdd: float, rd: float, rs: float, vg: float) -> float:
    # ID = K (VG - ID*RS - VT)^2 for VG-ID*RS > VT else 0
    def device(id_a: float) -> float:
        return emos_id(k, vt, vg - id_a * rs)

    def f(id_a: float) -> float:
        return id_a - device(id_a)

    lo, hi = 0.0, max(vdd / max(rd + rs, 1.0), 1.0)
    # Expand hi if needed
    if f(lo) >= 0:
        return 0.0
    for _ in range(60):
        if f(hi) >= 0:
            break
        hi *= 2.0
    if f(hi) < 0:
        return hi
    for _ in range(240):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def _solve_emos_feedback(*, k: float, vt: float, vdd: float, rd: float) -> float:
    # Source grounded, RG from drain to gate (IG~0): VGS = VD = VDD - ID*RD
    # ID = K (VDD - ID*RD - VT)^2, valid when VGS > VT
    def f(id_a: float) -> float:
        vgs = vdd - id_a * rd
        return id_a - emos_id(k, vt, vgs)

    lo, hi = 0.0, max(vdd / max(rd, 1.0), 1.0)
    if f(lo) >= 0:
        return 0.0
    for _ in range(60):
        if f(hi) >= 0:
            break
        hi *= 2.0
    if f(hi) < 0:
        return hi
    for _ in range(240):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def analyze_case(
    *,
    case_id: str | None = None,
    device: str,
    bias: str,
    vdd: float,
    rd: float = 0.0,
    rs: float = 0.0,
    rg: float = 1e6,
    r1: float = 0.0,
    r2: float = 0.0,
    vgg: float = 0.0,
    idss: float = 0.0,
    vp: float = 0.0,
    vt: float = 0.0,
    k: float = 0.0,
) -> FetResult:
    """Solve one N-channel FET DC bias case. SI units only."""

    device = (device or "").strip().lower()
    bias = (bias or "").strip().lower()
    if device not in DEVICE_LABEL:
        raise ValueError(f"ชนิดอุปกรณ์ไม่รองรับ: {device!r}")
    if bias not in BIAS_LABEL:
        raise ValueError(f"วิธีไบอัสไม่รองรับ: {bias!r}")

    vdd = _num("VDD", vdd, "V")
    rd = _num("RD", rd, "ohm")
    rs = _num("RS", rs, "ohm")
    rg = _num("RG", rg, "ohm")
    r1 = _num("R1", r1, "ohm")
    r2 = _num("R2", r2, "ohm")
    vgg = _num("VGG", vgg, "V")
    idss = _num("IDSS", idss, "A")
    vp = _num("VP", vp, "V")
    vt = _num("VT", vt, "V")
    k = _num("K", k, "A/V^2")

    _require_positive("VDD", vdd, "V")
    for name, value in (("RD", rd), ("RS", rs), ("RG", rg), ("R1", r1), ("R2", r2)):
        _require_non_negative(name, value, "ohm")

    # device-specific param validation
    if device in ("jfet", "dmos"):
        _require_positive("IDSS", idss, "A")
        _require_negative("VP", vp, "V")
    else:
        _require_positive("K", k, "A/V^2")
        # VT can be positive (normal n-channel enhancement); allow >=0 but typical >0
        if vt < 0:
            raise ValueError(f"VT ต้องไม่ติดลบสำหรับ e-MOSFET (N-channel) (ได้รับ {vt!r} V)")

    # bias-specific constraints
    if bias == "divider":
        if r1 <= 0 or r2 <= 0:
            raise ValueError("R1 และ R2 ต้องมากกว่า 0 สำหรับ Voltage-Divider Bias")
    if bias == "feedback":
        if device != "emos":
            raise ValueError("Drain-to-Gate Feedback ในใบงานนี้ใช้กับ e-MOSFET")
        if rs != 0:
            # keep simple/explicit; handout shows source grounded
            raise ValueError("Drain-to-Gate Feedback (EE09) ต้องใช้ RS = 0 (Source grounded)")
    if bias == "self":
        # self-bias uses RS; RG doesn't affect DC ideal
        pass
    if bias == "fixed" and device == "jfet" and vgg > 0:
        raise ValueError("VGG ต้องไม่มากกว่า 0 V สำหรับ JFET Fixed Bias (reverse-biased gate)")

    warnings: list[str] = []
    model_valid = True

    # Solve
    if bias == "feedback":
        vg = 0.0  # will set after
        idq = _solve_emos_feedback(k=k, vt=vt, vdd=vdd, rd=rd)
        vd = vdd - idq * rd
        vs = 0.0
        vg = vd  # drain-to-gate through RG, IG~0
        vgsq = vg - vs
        res_device = idq - emos_id(k, vt, vgsq)
        res_bias = vgsq - vd
    else:
        vg = _gate_voltage(vdd, vgg, r1, r2, bias)
        if device in ("jfet", "dmos"):
            allow_positive = device == "dmos"
            idq = _solve_shockley(
                idss=idss, vp=vp, vdd=vdd, rd=rd, rs=rs, vg=vg,
                allow_positive_vgs=allow_positive,
            )
            vgsq = vg - idq * rs
            res_device = idq - shockley_id(idss, vp, vgsq, allow_positive_vgs=allow_positive)
        else:
            idq = _solve_emos_fixed_or_divider(k=k, vt=vt, vdd=vdd, rd=rd, rs=rs, vg=vg)
            vgsq = vg - idq * rs
            res_device = idq - emos_id(k, vt, vgsq)
        vs = idq * rs
        vd = vdd - idq * rd
        res_bias = vgsq - (vg - idq * rs)

    vdsq = vd - vs
    # recompute cleanly
    vdsq = vdd - idq * (rd + rs)

    # Region / validity
    boundary = 0.0
    boundary_label = "VDS(sat,min)"
    if device in ("jfet", "dmos"):
        boundary = vgsq - vp  # VGS - VP (VP negative)
        boundary_label = "VDS(sat,min)=VGS-VP"
        if idq <= _RESIDUAL_TOL or vgsq <= vp + 1e-12:
            region = CUTOFF
            idq = 0.0 if idq < 0 else idq
            if idq <= _RESIDUAL_TOL:
                vgsq = vg - idq * rs
                vs = idq * rs
                vd = vdd - idq * rd
                vdsq = vdd - idq * (rd + rs)
                boundary = vgsq - vp
            warnings.append("อุปกรณ์อยู่ในย่าน Cutoff (IDQ ≈ 0) — ไม่ได้จุดทำงานนำกระแส")
            model_valid = True
        elif vdsq >= boundary - 1e-9:
            region = SATURATION
        else:
            region = OHMIC
            model_valid = False
            warnings.append(
                f"VDSQ ({vdsq:.3f} V) < VDS(sat,min) ({boundary:.3f} V): "
                "ไม่อยู่ใน Saturation — แบบจำลอง Shockley ไม่ครอบคลุมจุดนี้"
            )
        if device == "jfet" and vgsq > 1e-9:
            model_valid = False
            warnings.append(
                f"VGSQ ({vgsq:.3f} V) > 0: JFET N-channel ไม่ควรไบอัส gate ให้เป็นบวก (reverse-bias ไม่ถูกต้อง)"
            )
    else:
        boundary = vgsq - vt
        boundary_label = "VDS(sat,min)=VGS-VT"
        if vgsq <= vt + 1e-12 or idq <= _RESIDUAL_TOL:
            region = CUTOFF
            if idq < 0:
                idq = 0.0
            if idq <= _RESIDUAL_TOL:
                # keep consistent node voltages at cutoff
                if bias == "feedback":
                    vg = vdd
                    vd = vdd
                    vs = 0.0
                    vgsq = vg
                    vdsq = vdd
                else:
                    vgsq = vg
                    vs = 0.0
                    vd = vdd
                    vdsq = vdd
                boundary = vgsq - vt
            warnings.append("e-MOSFET อยู่ในย่าน Cutoff (VGS ≤ VT) — ไม่ได้จุดทำงานนำกระแส")
            model_valid = True
        elif vdsq >= boundary - 1e-9:
            region = SATURATION
        else:
            region = OHMIC
            model_valid = False
            warnings.append(
                f"VDSQ ({vdsq:.3f} V) < VGS-VT ({boundary:.3f} V): "
                "ไม่อยู่ใน Saturation — แบบจำลอง square-law saturation ไม่ครอบคลุมจุดนี้"
            )

    if vdsq < -1e-9:
        model_valid = False
        warnings.append("VDSQ < 0: ผลลัพธ์ไม่เป็นจริงทางกายภาพ (ตรวจ VDD/RD/RS/จุดทำงาน)")

    # near cutoff warning
    ref = idss if device in ("jfet", "dmos") else max(k * (max(vg - vt, 0.0) ** 2), 1e-12)
    if region != CUTOFF and ref > 0 and idq < _NEAR_CUTOFF_RATIO * ref:
        warnings.append(
            f"IDQ ({idq*1e6:.3f} µA) เล็กมาก (< 1% ของกระแสอ้างอิง) — ใกล้ Cutoff และไวต่อค่าพารามิเตอร์"
        )

    # residual sanity (recompute device residual after any cutoff normalization)
    if device in ("jfet", "dmos"):
        res_device = idq - shockley_id(idss, vp, vgsq, allow_positive_vgs=(device == "dmos"))
    else:
        res_device = idq - emos_id(k, vt, vgsq)
    if bias == "feedback":
        res_bias = vgsq - (vdd - idq * rd)
    else:
        res_bias = vgsq - (vg - idq * rs)

    if abs(res_device) > 1e-6 or abs(res_bias) > 1e-6:
        warnings.append("คำเตือน: residual สูงผิดปกติ — ควรตรวจอินพุต/ขอบเขตโมเดล")
        model_valid = False

    return FetResult(
        device=device,
        bias=bias,
        case_id=case_id or "",
        idq=idq,
        vgsq=vgsq,
        vdsq=vdsq,
        vg=vg,
        vs=vs,
        vd=vd,
        region=region,
        warnings=warnings,
        res_device=res_device,
        res_bias=res_bias,
        vds_boundary=boundary,
        boundary_label=boundary_label,
        model_valid=model_valid,
        transfer_label="Shockley" if device in ("jfet", "dmos") else "Square-law",
        idss=idss,
        vp=vp,
        vt=vt,
        k=k,
        vdd=vdd,
        rd=rd,
        rs=rs,
        r1=r1,
        r2=r2,
        rg=rg,
        vgg=vgg,
    )


def transfer_curve_points(
    *, device: str, idss: float = 0.0, vp: float = 0.0, vt: float = 0.0, k: float = 0.0,
    vgs_min: float = -6.0, vgs_max: float = 1.0, step: float = 0.05,
) -> list[tuple[float, float]]:
    device = device.lower()
    points: list[tuple[float, float]] = []
    n = max(2, int(math.ceil((vgs_max - vgs_min) / step)))
    for i in range(n + 1):
        vgs = vgs_min + i * step
        if i == n:
            vgs = vgs_max
        if device in ("jfet", "dmos"):
            allow_positive = device == "dmos"
            id_a = shockley_id(idss, vp, vgs, allow_positive_vgs=allow_positive)
        else:
            id_a = emos_id(k, vt, vgs)
        points.append((vgs, id_a))
    return points


def load_line_points(*, vdd: float, rd: float, rs: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """DC drain load line endpoints on (VDS, ID)."""
    # VDS = VDD - ID*(RD+RS) => ID = (VDD - VDS)/(RD+RS)
    if rd + rs <= 0:
        # vertical line at VDD
        return (vdd, 0.0), (vdd, 1.0)
    id_max = vdd / (rd + rs)
    return (vdd, 0.0), (0.0, id_max)


def bias_line_points(
    *, result: FetResult, vgs_min: float, vgs_max: float,
) -> list[tuple[float, float]]:
    """Bias relation on transfer graph as (VGS, ID) points."""
    b = result.bias
    d = result.device
    if b == "fixed":
        vgs = result.vgg
        return [(vgs, 0.0), (vgs, max(result.idss, result.k * max(vgs_max - result.vt, 0) ** 2, result.idq) * 1.2 + 1e-6)]
    if b == "feedback":
        # VGS = VDD - ID*RD
        # ID=0 => VGS=VDD; VGS=vgs_min => ID=(VDD-vgs_min)/RD
        if result.rd <= 0:
            return [(result.vdd, 0.0), (result.vdd, 1.0)]
        pts = []
        for vgs in (vgs_min, vgs_max, result.vgsq):
            id_a = (result.vdd - vgs) / result.rd
            pts.append((vgs, id_a))
        # use two sensible points
        id_at_min = (result.vdd - vgs_min) / result.rd
        id_at_max = (result.vdd - vgs_max) / result.rd
        return [(vgs_min, id_at_min), (vgs_max, id_at_max)]
    # self/divider: VGS = VG - ID*RS
    vg = result.vg
    if result.rs <= 0:
        return [(vg, 0.0), (vg, max(result.idss, result.idq) * 1.2 + 1e-6)]
    # ID = (VG - VGS)/RS
    id_at_min = (vg - vgs_min) / result.rs
    id_at_max = (vg - vgs_max) / result.rs
    return [(vgs_min, id_at_min), (vgs_max, id_at_max)]


def case_defaults(case_id: str) -> dict:
    """Reference defaults from Lab 06 handout, returned as SI (V, ohm, A, A/V^2)."""
    d = {
        "EE01": dict(case_id="EE01", device="jfet", bias="fixed",   vdd=16.0, rd=2e3, rs=0.0,  rg=1e6, r1=0.0,   r2=0.0,   vgg=-2.0, idss=8e-3, vp=-4.0, vt=0.0, k=0.0),
        "EE02": dict(case_id="EE02", device="jfet", bias="self",    vdd=15.0, rd=2e3, rs=1e3,  rg=1e6, r1=0.0,   r2=0.0,   vgg=0.0,  idss=8e-3, vp=-4.0, vt=0.0, k=0.0),
        "EE03": dict(case_id="EE03", device="jfet", bias="divider", vdd=15.0, rd=1e3, rs=1e3,  rg=1e6, r1=400e3, r2=100e3, vgg=0.0,  idss=8e-3, vp=-4.0, vt=0.0, k=0.0),
        "EE04": dict(case_id="EE04", device="dmos", bias="fixed",   vdd=15.0, rd=0.5e3, rs=0.0, rg=1e6, r1=0.0,   r2=0.0,   vgg=1.0,  idss=8e-3, vp=-4.0, vt=0.0, k=0.0),
        "EE05": dict(case_id="EE05", device="dmos", bias="self",    vdd=15.0, rd=1e3, rs=0.5e3, rg=1e6, r1=0.0,  r2=0.0,   vgg=0.0,  idss=8e-3, vp=-4.0, vt=0.0, k=0.0),
        "EE06": dict(case_id="EE06", device="dmos", bias="divider", vdd=15.0, rd=0.5e3, rs=0.2e3,rg=1e6,r1=400e3, r2=100e3, vgg=0.0,  idss=8e-3, vp=-4.0, vt=0.0, k=0.0),
        "EE07": dict(case_id="EE07", device="emos", bias="fixed",   vdd=15.0, rd=2e3, rs=0.0,  rg=1e6, r1=0.0,   r2=0.0,   vgg=4.0,  idss=0.0,  vp=0.0,  vt=2.0, k=1e-3),
        "EE08": dict(case_id="EE08", device="emos", bias="divider", vdd=15.0, rd=2e3, rs=0.5e3,rg=1e6, r1=200e3, r2=100e3, vgg=0.0,  idss=0.0,  vp=0.0,  vt=2.0, k=0.5e-3),
        "EE09": dict(case_id="EE09", device="emos", bias="feedback",vdd=12.0, rd=2e3, rs=0.0,  rg=10e6,r1=0.0,   r2=0.0,   vgg=0.0,  idss=0.0,  vp=0.0,  vt=2.0, k=1e-3),
    }
    if case_id not in d:
        raise ValueError(f"ไม่รู้จักกรณี {case_id}")
    return dict(d[case_id])
