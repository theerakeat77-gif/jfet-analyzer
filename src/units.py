"""แปลงหน่วยรับเข้า → SI และจัดรูปแบบผลลัพธ์

หลักการ (DD-03): ทุกการคำนวณใช้ SI (A, Ω, V) เท่านั้น ฟังก์ชันในไฟล์นี้
เป็นด่านเดียวที่รับ/คายหน่วยอื่น เพื่อไม่ให้เกิดการผสมหน่วยกลางสมการ
"""

from __future__ import annotations

import re

KINDS = ("current", "voltage", "resistance")

# 1 หน่วย = กี่หน่วย SI
_UNITS: dict[str, dict[str, float]] = {
    "current": {"A": 1.0, "mA": 1e-3, "uA": 1e-6, "µA": 1e-6},
    "voltage": {"V": 1.0, "mV": 1e-3},
    "resistance": {
        "ohm": 1.0,
        "Ω": 1.0,
        "k": 1e3,
        "kohm": 1e3,
        "kΩ": 1e3,
        "M": 1e6,
        "Mohm": 1e6,
        "MΩ": 1e6,
    },
}

_DEFAULTS = {"current": "mA", "voltage": "V", "resistance": "k"}

_NUMBER = re.compile(
    r"(?P<value>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
    r"(?P<unit>[^\d\s.,]*)"
)


def _table(kind: str) -> dict[str, float]:
    if kind not in _UNITS:
        raise ValueError(
            f"ชนิดหน่วย '{kind}' ไม่รู้จัก (รองรับ: {', '.join(KINDS)})"
        )
    return _UNITS[kind]


def parse_quantity(text: str, kind: str, default_unit: str | None = None) -> float:
    """แปลงข้อความ เช่น ``"2k"`` เป็นค่า SI (2000.0)

    ``text`` = ตัวเลข + หน่วย (ไม่ใส่หน่วย = ใช้ ``default_unit``)
    """
    table = _table(kind)
    default = default_unit or _DEFAULTS[kind]
    if default not in table:
        raise ValueError(f"หน่วยเริ่มต้น '{default}' ไม่รองรับสำหรับ {kind}")

    raw = "" if text is None else str(text).strip()
    match = _NUMBER.fullmatch(raw)
    if match is None:
        raise ValueError(
            f"ค่า '{text}' ไม่ถูกต้อง: ต้องเป็นตัวเลขตามด้วยหน่วย "
            f"({', '.join(table)}) เช่น 8mA, 2k, -4V"
        )

    value = float(match.group("value"))
    unit = match.group("unit") or default
    if unit not in table:
        raise ValueError(
            f"หน่วย '{unit}' ไม่รองรับสำหรับ {kind} "
            f"(รองรับ: {', '.join(table)})"
        )
    return value * table[unit]


def format_value(value_si: float, kind: str) -> str:
    """จัดรูปแบบค่า SI ให้อ่านง่ายพร้อมหน่วย (mA/µA, V, Ω/kΩ/MΩ)"""
    _table(kind)  # validate kind
    if kind == "current":
        if value_si != 0.0 and abs(value_si) < 1e-3:
            return f"{value_si * 1e6:.3f} µA"
        return f"{value_si * 1e3:.3f} mA"
    if kind == "voltage":
        return f"{value_si:.3f} V"

    magnitude = abs(value_si)
    if magnitude >= 1e6:
        return f"{value_si / 1e6:.3f} MΩ"
    if magnitude >= 1e3:
        return f"{value_si / 1e3:.3f} kΩ"
    return f"{value_si:.3f} Ω"
