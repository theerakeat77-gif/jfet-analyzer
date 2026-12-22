"""Small web layer for JFET Analyzer (standard library only — no Flask).

Serves ``web/index.html`` and a JSON endpoint ``POST /api/solve`` that reuses
the same Python modules as the CLI (``units``, ``jfet_model``, ``self_bias``),
so the web page never duplicates the equations.

Run:
    python src/web_server.py            # http://127.0.0.1:8000/
    python src/web_server.py --port 8080 --open
"""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from jfet_model import transfer_curve, transfer_current
from self_bias import solve_bias
from units import format_value, parse_quantity
from fet_solver import (
    CASES,
    DEVICE_LABEL,
    BIAS_LABEL,
    analyze_case,
    bias_line_points,
    case_defaults,
    load_line_points,
    transfer_curve_points,
)

ROOT = Path(__file__).resolve().parents[1]
INDEX_PATH = ROOT / "web" / "index.html"

DEFAULTS = {
    "idss": "8mA",
    "vp": "-4V",
    "vdd": "15V",
    "rd": "2k",
    "rs": "1k",
    "rg": "1M",
    "vgg": "0",
    "vgs": "0",
    "step": "0.1",
}


def _quantity(payload: dict, key: str, name: str, kind: str, default_unit: str) -> float:
    raw = payload.get(key, DEFAULTS[key])
    if raw is None:
        raw = DEFAULTS[key]
    try:
        return parse_quantity(str(raw), kind, default_unit)
    except ValueError as exc:
        raise ValueError(f"{name}: {exc}") from None


def solve_payload(payload: dict) -> dict:
    """Turn one JSON request into the response shown by the web page.

    Raises ``ValueError`` for invalid inputs (mapped to HTTP 400 by the handler).
    """
    if not isinstance(payload, dict):
        raise ValueError("ข้อมูลที่ส่งต้องเป็น JSON object")

    idss = _quantity(payload, "idss", "IDSS", "current", "mA")
    vp = _quantity(payload, "vp", "VP", "voltage", "V")
    vdd = _quantity(payload, "vdd", "VDD", "voltage", "V")
    rd = _quantity(payload, "rd", "RD", "resistance", "k")
    rs = _quantity(payload, "rs", "RS", "resistance", "k")
    rg = _quantity(payload, "rg", "RG", "resistance", "k")
    vgg = _quantity(payload, "vgg", "VGG", "voltage", "V")
    step = _quantity(payload, "step", "step", "voltage", "V")

    qpoint = solve_bias(vdd, rd, rs, vgg, idss, vp, rg_ohm=rg)
    points = transfer_curve(idss, vp, step)

    display = {
        "idq": format_value(qpoint.idq, "current"),
        "idq_si": f"{qpoint.idq:.3e} A",
        "vgsq": format_value(qpoint.vgsq, "voltage"),
        "vgsq_mv": f"{qpoint.vgsq * 1e3:.3f} mV",
        "vdsq": format_value(qpoint.vdsq, "voltage"),
        "vg": format_value(qpoint.vg, "voltage"),
        "vd": format_value(qpoint.vd, "voltage"),
        "vs": format_value(qpoint.vs, "voltage"),
        "vds_sat_min": format_value(qpoint.vds_sat_min, "voltage"),
        "mode": "Self-Bias (VG = 0)" if vgg == 0 else "Gate Bias",
        "rg": format_value(rg, "resistance"),
        "res_shockley": f"{qpoint.res_shockley:.3e} A",
        "res_bias": f"{qpoint.res_bias:.3e} V",
        "res_shockley_pass": abs(qpoint.res_shockley) <= 1e-9,
        "res_bias_pass": abs(qpoint.res_bias) <= 1e-9,
        "id_ohmic": (
            format_value(qpoint.id_ohmic, "current")
            if qpoint.id_ohmic is not None
            else None
        ),
        "vds_ohmic": (
            format_value(qpoint.vds_ohmic, "voltage")
            if qpoint.vds_ohmic is not None
            else None
        ),
    }

    return {
        "ok": True,
        "region": qpoint.region,
        "warnings": qpoint.warnings,
        "display": display,
        "qpoint": {
            "idq": qpoint.idq,
            "vgsq": qpoint.vgsq,
            "vdsq": qpoint.vdsq,
            "vd": qpoint.vd,
            "vs": qpoint.vs,
            "vg": qpoint.vg,
            "vds_sat_min": qpoint.vds_sat_min,
            "res_shockley": qpoint.res_shockley,
            "res_bias": qpoint.res_bias,
            "id_ohmic": qpoint.id_ohmic,
            "vds_ohmic": qpoint.vds_ohmic,
        },
        "curve": {
            "vgs": [point[0] for point in points],
            "id_ma": [point[1] * 1e3 for point in points],
            "sample_count": len(points),
            "step": step,
            "vp": vp,
            "idss_ma": idss * 1e3,
            "vgg": vgg,
            "rs_kohm": rs / 1e3,
        },
    }


def transfer_payload(payload: dict) -> dict:
    """Evaluate one Transfer Point (VGS -> ID) using the shared Shockley model."""
    if not isinstance(payload, dict):
        raise ValueError("ข้อมูลที่ส่งต้องเป็น JSON object")

    device = str(payload.get("device") or "jfet").strip().lower()
    idss = _quantity(payload, "idss", "IDSS", "current", "mA")
    vp = _quantity(payload, "vp", "VP", "voltage", "V")
    vgs = _quantity(payload, "vgs", "VGS", "voltage", "V")

    if device == "emos":
        # e-MOSFET uses square-law; keep endpoint simple for JFET/d-MOS.
        raise ValueError("Transfer point (Shockley) ใช้ได้กับ JFET/d-MOSFET เท่านั้น")

    if device == "dmos":
        # allow VGS > 0 for depletion MOSFET
        if not math.isfinite(vgs):
            raise ValueError(f"VGS ต้องเป็นจำนวนจริง (ได้รับ {vgs!r})")
        if vgs <= vp:
            id_a = 0.0
        else:
            id_a = idss * (1.0 - vgs / vp) ** 2
    else:
        id_a = transfer_current(idss, vp, vgs)
    cutoff = vgs <= vp
    return {
        "ok": True,
        "cutoff": cutoff,
        "id_a": id_a,
        "vgs_v": vgs,
        "vp_v": vp,
        "idss_a": idss,
        "display": {
            "id": format_value(id_a, "current"),
            "id_si": f"{id_a:.3e} A",
            "vgs": format_value(vgs, "voltage"),
            "vgs_mv": f"{vgs * 1e3:.3f} mV",
            "vp": format_value(vp, "voltage"),
            "idss": format_value(idss, "current"),
            "status": "CUTOFF" if cutoff else "CONDUCTING",
        },
    }


def _q(payload: dict, key: str, name: str, kind: str, default: str) -> float:
    raw = payload.get(key, default)
    if raw is None or raw == "":
        raw = default
    try:
        return parse_quantity(str(raw), kind, default_unit={"current": "mA", "voltage": "V", "resistance": "k"}.get(kind))
    except ValueError as exc:
        raise ValueError(f"{name}: {exc}") from None


def _q_k(payload: dict, key: str, name: str, default: str) -> float:
    """K in mA/V^2 by default; also accepts A/V^2 if given as small decimal."""
    raw = payload.get(key, default)
    if raw is None or raw == "":
        raw = default
    text = str(raw).strip()
    # accept plain number as mA/V^2
    try:
        val = float(text)
        # heuristic: values <= 0.1 likely already A/V^2? No, keep simple: treat as mA/V^2.
        return val * 1e-3
    except ValueError:
        pass
    # allow suffix like "1mA/V^2" not supported; keep simple
    raise ValueError(f"{name}: ต้องเป็นตัวเลขหน่วย mA/V^2 (ได้รับ {raw!r})")


def analyze_payload(payload: dict) -> dict:
    """Lab 06 general FET analysis endpoint."""
    if not isinstance(payload, dict):
        raise ValueError("ข้อมูลที่ส่งต้องเป็น JSON object")

    case_id = str(payload.get("case_id") or "").strip().upper() or None
    if case_id == "CUSTOM":
        case_id = None
    defaults = case_defaults(case_id) if case_id in CASES else case_defaults("EE02")

    device = str(payload.get("device") or defaults["device"]).strip().lower()
    bias = str(payload.get("bias") or defaults["bias"]).strip().lower()

    # Map defaults (SI) to display strings for parsing consistency
    def ds(key, kind):
        v = defaults[key]
        if kind == "current":
            return f"{v*1000}mA"
        if kind == "resistance":
            return f"{v/1000}k"
        return f"{v}V"

    vdd = _q(payload, "vdd", "VDD", "voltage", ds("vdd", "voltage"))
    rd = _q(payload, "rd", "RD", "resistance", ds("rd", "resistance"))
    rs = _q(payload, "rs", "RS", "resistance", ds("rs", "resistance"))
    rg = _q(payload, "rg", "RG", "resistance", ds("rg", "resistance"))
    r1 = _q(payload, "r1", "R1", "resistance", ds("r1", "resistance"))
    r2 = _q(payload, "r2", "R2", "resistance", ds("r2", "resistance"))
    vgg = _q(payload, "vgg", "VGG", "voltage", ds("vgg", "voltage"))
    idss = _q(payload, "idss", "IDSS", "current", ds("idss", "current"))
    vp = _q(payload, "vp", "VP", "voltage", ds("vp", "voltage"))
    vt = _q(payload, "vt", "VT", "voltage", ds("vt", "voltage"))
    k = _q_k(payload, "k", "K", str(defaults["k"] * 1000))

    r = analyze_case(
        case_id=case_id, device=device, bias=bias,
        vdd=vdd, rd=rd, rs=rs, rg=rg, r1=r1, r2=r2, vgg=vgg,
        idss=idss, vp=vp, vt=vt, k=k,
    )

    # transfer curve
    if r.device in ("jfet", "dmos"):
        vgs_min = min(r.vp, r.vgsq, -abs(r.vp) - 0.5)
        vgs_max = max(0.0, r.vgsq, r.vgg, 1.0) if r.device == "dmos" else max(0.0, r.vgsq)
        vgs_max = vgs_max + 0.5 if r.device == "dmos" else 0.0
        if vgs_max < 0.5 and r.device == "dmos":
            vgs_max = max(1.0, r.vgsq + 0.5)
        tpoints = transfer_curve_points(device=r.device, idss=r.idss, vp=r.vp, vgs_min=vgs_min, vgs_max=vgs_max, step=0.05)
    else:
        vgs_min = 0.0
        vgs_max = max(r.vdd, r.vgsq + 2.0, r.vt + 5.0)
        tpoints = transfer_curve_points(device=r.device, vt=r.vt, k=r.k, vgs_min=vgs_min, vgs_max=vgs_max, step=0.05)

    bline = bias_line_points(result=r, vgs_min=vgs_min, vgs_max=vgs_max)
    ll = load_line_points(vdd=r.vdd, rd=r.rd, rs=r.rs)

    display = {
        "idq": format_value(r.idq, "current"),
        "vgsq": format_value(r.vgsq, "voltage"),
        "vdsq": format_value(r.vdsq, "voltage"),
        "vg": format_value(r.vg, "voltage"),
        "vd": format_value(r.vd, "voltage"),
        "vs": format_value(r.vs, "voltage"),
        "vds_boundary": format_value(r.vds_boundary, "voltage"),
        "boundary_label": r.boundary_label,
        "region": r.region,
        "model_valid": r.model_valid,
        "mode": BIAS_LABEL.get(r.bias, r.bias),
        "device_label": DEVICE_LABEL.get(r.device, r.device),
        "case_label": CASES.get(r.case_id, {}).get("label", r.case_id or "Custom"),
        "res_device": f"{r.res_device:.3e} A",
        "res_bias": f"{r.res_bias:.3e} V",
        "res_device_pass": abs(r.res_device) <= 1e-6,
        "res_bias_pass": abs(r.res_bias) <= 1e-6,
    }

    return {
        "ok": True,
        "case_id": r.case_id,
        "device": r.device,
        "bias": r.bias,
        "region": r.region,
        "model_valid": r.model_valid,
        "warnings": r.warnings,
        "display": display,
        "qpoint": {
            "idq": r.idq, "vgsq": r.vgsq, "vdsq": r.vdsq,
            "vg": r.vg, "vs": r.vs, "vd": r.vd,
            "vds_boundary": r.vds_boundary,
            "res_device": r.res_device, "res_bias": r.res_bias,
        },
        "transfer": {
            "vgs": [p[0] for p in tpoints],
            "id_ma": [p[1] * 1000 for p in tpoints],
            "label": r.transfer_label,
        },
        "bias_line": {
            "vgs": [p[0] for p in bline],
            "id_ma": [p[1] * 1000 for p in bline],
        },
        "load_line": {
            "vds": [ll[0][0], ll[1][0]],
            "id_ma": [ll[0][1] * 1000, ll[1][1] * 1000],
        },
    }


class JfetHandler(BaseHTTPRequestHandler):
    server_version = "JfetAnalyzerWeb/1.0"

    def log_message(self, format, *args):  # noqa: A002 - silence per-request logs
        return

    def _send_bytes(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, data: dict) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, body, "application/json; charset=utf-8")

    def do_GET(self):  # noqa: N802 - http.server API
        path = urlsplit(self.path).path
        if path in ("/", "/index.html"):
            try:
                body = INDEX_PATH.read_bytes()
            except OSError:
                self._send_json(500, {"ok": False, "error": "ไม่พบ web/index.html"})
                return
            self._send_bytes(200, body, "text/html; charset=utf-8")
            return
        if path == "/favicon.ico":
            self._send_bytes(204, b"", "image/x-icon")
            return
        self._send_json(404, {"ok": False, "error": "ไม่พบหน้าที่ต้องการ"})

    def do_POST(self):  # noqa: N802 - http.server API
        path = urlsplit(self.path).path
        solvers = {
            "/api/solve": solve_payload,
            "/api/transfer": transfer_payload,
            "/api/analyze": analyze_payload,
        }
        solver = solvers.get(path)
        if solver is None:
            self._send_json(404, {"ok": False, "error": "ไม่พบ API endpoint"})
            return

        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            length = 0
        raw = self.rfile.read(min(max(length, 0), 1024 * 1024))

        try:
            payload = json.loads(raw.decode("utf-8")) if raw else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"ok": False, "error": "JSON ไม่ถูกต้อง"})
            return

        try:
            result = solver(payload)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return
        self._send_json(200, result)


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), JfetHandler)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="web_server",
        description="Serve the JFET Analyzer web page (standard library only).",
    )
    parser.add_argument("--host", default="127.0.0.1", help="bind address")
    parser.add_argument("--port", type=int, default=8000, help="port (default 8000)")
    parser.add_argument("--open", action="store_true", help="open the page in a browser")
    args = parser.parse_args(argv)

    server = create_server(args.host, args.port)
    host, port = server.server_address[:2]
    url = f"http://{host}:{port}/"
    print(f"JFET Analyzer web page: {url}")
    print("Press Ctrl+C to stop.")
    if args.open:
        import webbrowser

        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
