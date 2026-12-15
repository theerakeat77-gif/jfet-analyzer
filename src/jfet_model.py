"""แบบจำลอง Transfer Characteristic ของ N-channel JFET (Shockley)

    ID = IDSS (1 - VGS / VP)^2     ใช้ได้เมื่อ  VP <= VGS <= 0
    VGS <= VP                      -> Cutoff, ID = 0
    VGS > 0                        -> นอกขอบเขต Lab -> ValueError

ทุกค่าเป็น SI: กระแส A, แรงดัน V
"""

from __future__ import annotations

import math

DEFAULT_STEP = 0.1  # V


def validate_transfer_inputs(idss_a: float, vp_v: float, vgs_v: float) -> None:
    """ตรวจขอบเขตของพารามิเตอร์ก่อนใช้สมการ (Error != Result)"""
    if not math.isfinite(idss_a) or idss_a <= 0:
        raise ValueError(f"IDSS ต้องมากกว่า 0 (ได้รับ {idss_a!r} A)")
    if not math.isfinite(vp_v) or vp_v >= 0:
        raise ValueError(
            f"VP ต้องน้อยกว่า 0 สำหรับ N-channel JFET (ได้รับ {vp_v!r} V)"
        )
    if not math.isfinite(vgs_v):
        raise ValueError(f"VGS ต้องเป็นจำนวนจริง (ได้รับ {vgs_v!r})")
    if vgs_v > 0:
        raise ValueError(
            f"VGS ต้องไม่มากกว่า 0 V ในโหมดนี้ (ได้รับ {vgs_v!r} V) — "
            "นอกขอบเขตแบบจำลองของ Lab นี้"
        )


def transfer_current(idss_a: float, vp_v: float, vgs_v: float) -> float:
    """กระแส Drain (A) จากสมการ Shockley แบบ piecewise"""
    validate_transfer_inputs(idss_a, vp_v, vgs_v)
    if vgs_v <= vp_v:  # Cutoff — ห้ามใช้พหุนามต่อ (DD-01)
        return 0.0
    return idss_a * (1.0 - vgs_v / vp_v) ** 2


def transfer_curve(
    idss_a: float, vp_v: float, step: float = DEFAULT_STEP
) -> list[tuple[float, float]]:
    """ชุดข้อมูล (VGS, ID) ตั้งแต่ VGS = VP ถึง 0 V ทุก ๆ ``step`` โวลต์"""
    validate_transfer_inputs(idss_a, vp_v, 0.0)
    if not math.isfinite(step) or step <= 0:
        raise ValueError(f"step ต้องมากกว่า 0 (ได้รับ {step!r} V)")

    span = abs(vp_v)
    count = round(span / step)
    if count < 1:
        raise ValueError(
            f"step {step!r} V ใหญ่เกินช่วง VP..0 (VP = {vp_v!r} V)"
        )

    points: list[tuple[float, float]] = []
    for index in range(count + 1):
        if index == count:
            vgs = 0.0  # ปลายบนต้องเป็น 0.0 พอดี ไม่สะสมความคลาดเคลื่อน
        else:
            vgs = vp_v + index * step
        points.append((vgs, transfer_current(idss_a, vp_v, vgs)))
    return points
