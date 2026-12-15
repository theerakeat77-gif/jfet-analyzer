"""หา DC Bias Q-point ของ N-channel JFET (Self-Bias / Gate Bias)

    VGS = VGG - ID * RS        (VGG = 0 -> Self-Bias ตามใบงาน)
    VDS = VDD - ID * (RD + RS)
    VG  = VGG,  VS = ID * RS,  VD = VDD - ID * RD

แก้สมการด้วย Bisection บน [0, IDSS] (DD-01) แล้วตรวจย่านการทำงาน (DD-02: ไม่ clamp)
ทุกค่าเป็น SI: A, Ω, V
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from jfet_model import transfer_current

SATURATION = "SATURATION"
OHMIC = "OHMIC"
CUTOFF = "CUTOFF"

_NEAR_CUTOFF_RATIO = 0.01  # 1% ของ IDSS
_RESIDUAL_TOL = 1e-9


@dataclass
class QPoint:
    idq: float
    vgsq: float
    vdsq: float
    vd: float
    vs: float
    vg: float
    region: str
    warnings: list[str] = field(default_factory=list)
    res_shockley: float = 0.0
    res_bias: float = 0.0
    vds_sat_min: float = 0.0
    id_ohmic: float | None = None
    vds_ohmic: float | None = None


def validate_bias_inputs(
    vdd_v: float,
    rd_ohm: float,
    rs_ohm: float,
    rg_ohm: float,
    vgg_v: float,
    idss_a: float,
    vp_v: float,
) -> None:
    """ตรวจขอบเขตอินพุตของโหมดไบแอส (Error != Result)"""
    checks = (
        (vdd_v, "VDD", "V", lambda x: x > 0, "ต้องมากกว่า 0"),
        (rd_ohm, "RD", "Ω", lambda x: x >= 0, "ต้องไม่ติดลบ"),
        (rs_ohm, "RS", "Ω", lambda x: x >= 0, "ต้องไม่ติดลบ"),
        (rg_ohm, "RG", "Ω", lambda x: x >= 0, "ต้องไม่ติดลบ"),
        (vgg_v, "VGG", "V", lambda x: x <= 0, "ต้องไม่มากกว่า 0 (Gate ต้องไม่ไบอัสบวก)"),
        (idss_a, "IDSS", "A", lambda x: x > 0, "ต้องมากกว่า 0"),
        (vp_v, "VP", "V", lambda x: x < 0, "ต้องน้อยกว่า 0 สำหรับ N-channel JFET"),
    )
    for value, name, unit, ok, rule in checks:
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{name} ต้องเป็นจำนวนจริง (ได้รับ {value!r})")
        if not ok(value):
            raise ValueError(f"{name} {rule} (ได้รับ {value!r} {unit})")


def _bisect_current(
    vdd: float, rd: float, rs: float, vgg: float, idss: float, vp: float
) -> float:
    def f(current: float) -> float:
        return current - transfer_current(idss, vp, vgg - current * rs)

    low, high = 0.0, idss
    if f(low) >= 0.0:
        return 0.0
    if f(high) <= 0.0:  # ไม่ควรเกิดเมื่อ f ใช้ transfer_current แบบ piecewise
        return high
    for _ in range(200):
        mid = 0.5 * (low + high)
        if f(mid) > 0.0:
            high = mid
        else:
            low = mid
    return 0.5 * (low + high)


def classify_region(
    vgsq: float, vdsq: float, vp: float, idq: float, idss: float
) -> tuple[str, list[str]]:
    """ตัดสินย่านการทำงานและคำเตือนที่ต้องแสดงคู่กัน"""
    warnings: list[str] = []
    vds_sat_min = vgsq - vp

    if idq <= 0.0 or vgsq <= vp:
        region = CUTOFF
        warnings.append("JFET อยู่ในย่าน Cutoff (IDQ ≈ 0) — ไม่มีจุดทำงาน")
    elif vdsq >= vds_sat_min:
        region = SATURATION
    else:
        region = OHMIC
        warnings.append(
            f"VDSQ ({vdsq:.3f} V) < VDS(sat,min) ({vds_sat_min:.3f} V): "
            "ไม่อยู่ใน Saturation (Ohmic/Triode) — แบบจำลอง Shockley ใช้ไม่ได้"
        )

    if vdsq < 0.0:
        warnings.append(
            "VDSQ < 0: แบบจำลองไม่ครอบคลุม "
            "(แรงดันไฟเลี้ยงต่ำหรือ RD/RS ใหญ่เกินไป)"
        )
    if idq > 0.0 and idq < _NEAR_CUTOFF_RATIO * idss:
        warnings.append(
            f"IDQ ({idq * 1e6:.3f} µA) < 1% ของ IDSS "
            f"({_NEAR_CUTOFF_RATIO * idss * 1e3:.3f} mA): ใกล้ Cutoff — "
            "ไวต่อความคลาดเคลื่อนของอุปกรณ์มาก"
        )
    return region, warnings


def residuals(
    qpoint: QPoint, idss: float, vp: float, rs: float, vgg: float
) -> tuple[float, float]:
    """แทนค่ากลับในสมการ Shockley และสมการไบแอส (DD-06)"""
    res_shockley = qpoint.idq - transfer_current(idss, vp, qpoint.vgsq)
    res_bias = qpoint.vgsq - vgg + qpoint.idq * rs
    return res_shockley, res_bias


def ohmic_reference(
    vdd: float, rd: float, rs: float, vgg: float, idss: float, vp: float
) -> tuple[float, float] | None:
    """คำตอบย่าน Ohmic สำหรับ "เทียบเท่านั้น" (FR-10 / DD-08)

    ID = (IDSS/VP²)[2(VGS-VP)VDS - VDS²], VGS = VGG - ID*RS, VDS = VDD - ID*(RD+RS)
    """
    k = idss / vp**2
    total_r = rd + rs
    w = vgg - vp  # VGG - VP

    a = k * (2.0 * rs * total_r - total_r**2)
    b = k * (2.0 * vdd * total_r - 2.0 * w * total_r - 2.0 * rs * vdd) - 1.0
    c = k * (2.0 * w * vdd - vdd**2)

    roots: list[float] = []
    if abs(a) < 1e-18:
        if abs(b) < 1e-18:
            return None
        roots.append(-c / b)
    else:
        disc = b * b - 4.0 * a * c
        if disc < 0.0:
            return None
        sqrt_disc = math.sqrt(disc)
        roots.extend(((-b + sqrt_disc) / (2.0 * a), (-b - sqrt_disc) / (2.0 * a)))

    best: tuple[float, float] | None = None
    for current in roots:
        if current <= 0.0:
            continue
        vds = vdd - current * total_r
        vgs = vgg - current * rs
        if 0.0 <= vds <= vgs - vp + 1e-12:
            if best is None or current > best[0]:
                best = (current, vds)
    return best


def solve_bias(
    vdd: float,
    rd: float,
    rs: float,
    vgg: float,
    idss: float,
    vp: float,
    rg_ohm: float = 0.0,
) -> QPoint:
    """หา Q-point จากพารามิเตอร์วงจร (SI ทั้งหมด)

    ``rg_ohm`` รับมาเพื่อตรวจขอบเขตเท่านั้น (RG ≥ 0) — ไม่มีผลต่อ Q-point เพราะ IG ≈ 0
    """
    validate_bias_inputs(vdd, rd, rs, rg_ohm, vgg, idss, vp)

    idq = _bisect_current(vdd, rd, rs, vgg, idss, vp)
    vgsq = vgg - idq * rs
    vs = idq * rs
    vd = vdd - idq * rd
    vdsq = vd - vs

    region, warnings = classify_region(vgsq, vdsq, vp, idq, idss)

    qpoint = QPoint(
        idq=idq,
        vgsq=vgsq,
        vdsq=vdsq,
        vd=vd,
        vs=vs,
        vg=vgg,
        region=region,
        warnings=warnings,
        vds_sat_min=vgsq - vp,
    )
    qpoint.res_shockley, qpoint.res_bias = residuals(qpoint, idss, vp, rs, vgg)
    if (
        abs(qpoint.res_shockley) > _RESIDUAL_TOL
        or abs(qpoint.res_bias) > _RESIDUAL_TOL
    ):
        qpoint.warnings.append(
            "Residual เกินเกณฑ์ 1e-9: ผลคำนวณไม่ผ่านการตรวจแทนกลับ "
            f"(Shockley {qpoint.res_shockley:.3e} A, Bias {qpoint.res_bias:.3e} V)"
        )

    if region == OHMIC:
        reference = ohmic_reference(vdd, rd, rs, vgg, idss, vp)
        if reference is not None:
            qpoint.id_ohmic, qpoint.vds_ohmic = reference
    return qpoint
