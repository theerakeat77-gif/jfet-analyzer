"""Web layer tests: static page + JSON API reusing the Python solver."""
import json
import threading
import unittest
import urllib.error
import urllib.request

import _bootstrap  # noqa: F401

from web_server import create_server

BASE_PAYLOAD = {
    "idss": "8mA",
    "vp": "-4V",
    "vdd": "15V",
    "rd": "2k",
    "rs": "1k",
    "rg": "1M",
    "vgg": "0",
}


class WebServerTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server("127.0.0.1", 0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        host, port = cls.server.server_address[:2]
        cls.base = f"http://{host}:{port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=5) as response:
                return response.status, response.headers.get("Content-Type", ""), response.read()
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, exc.headers.get("Content-Type", ""), exc.read()
            finally:
                exc.close()

    def post_raw(self, path, body: bytes):
        request = urllib.request.Request(
            self.base + path,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode("utf-8"))
            finally:
                exc.close()

    def post(self, payload, path="/api/solve"):
        return self.post_raw(path, json.dumps(payload).encode("utf-8"))


class TestStaticPage(WebServerTestCase):
    def test_index_page_served(self):
        status, content_type, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", content_type)
        text = body.decode("utf-8")
        self.assertIn("JFET Analyzer", text)
        self.assertIn('id="form"', text)
        self.assertIn("/api/solve", text)
        self.assertIn('id="vgs"', text)
        self.assertIn("/api/transfer", text)
        self.assertIn('id="transfer-result"', text)

    def test_unknown_path_returns_404(self):
        status, content_type, body = self.get("/nope")
        self.assertEqual(status, 404)
        data = json.loads(body.decode("utf-8"))
        self.assertFalse(data["ok"])


class TestSolveApi(WebServerTestCase):
    def test_ac04_self_bias(self):
        status, data = self.post(BASE_PAYLOAD)
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["region"], "SATURATION")
        self.assertEqual(data["warnings"], [])
        self.assertEqual(data["display"]["idq"], "2.000 mA")
        self.assertEqual(data["display"]["vgsq"], "-2.000 V")
        self.assertEqual(data["display"]["vdsq"], "9.000 V")
        self.assertEqual(data["display"]["vds_sat_min"], "2.000 V")
        self.assertEqual(data["display"]["mode"], "Self-Bias (VG = 0)")
        self.assertTrue(data["display"]["res_shockley_pass"])
        self.assertTrue(data["display"]["res_bias_pass"])
        self.assertIsNone(data["display"]["id_ohmic"])
        curve = data["curve"]
        self.assertEqual(curve["sample_count"], 41)
        self.assertEqual(len(curve["vgs"]), 41)
        self.assertAlmostEqual(curve["vgs"][0], -4.0, places=12)
        self.assertAlmostEqual(curve["vgs"][-1], 0.0, places=12)
        self.assertAlmostEqual(curve["id_ma"][-1], 8.0, places=9)

    def test_ac05_ohmic_warning_and_reference(self):
        payload = dict(BASE_PAYLOAD, vdd="6V")
        status, data = self.post(payload)
        self.assertEqual(status, 200)
        self.assertEqual(data["region"], "OHMIC")
        self.assertTrue(data["warnings"])
        self.assertEqual(data["display"]["id_ohmic"], "1.694 mA")
        self.assertEqual(data["display"]["vds_ohmic"], "0.917 V")
        self.assertAlmostEqual(data["qpoint"]["id_ohmic"], 1.694254e-3, places=9)

    def test_ac11_gate_bias(self):
        payload = {
            "idss": "10mA", "vp": "-8V", "vdd": "16V",
            "rd": "2k", "rs": "0", "rg": "1M", "vgg": "-2V",
        }
        status, data = self.post(payload)
        self.assertEqual(status, 200)
        self.assertEqual(data["region"], "OHMIC")
        self.assertTrue(data["warnings"])
        self.assertEqual(data["display"]["idq"], "5.625 mA")
        self.assertEqual(data["display"]["vdsq"], "4.750 V")
        self.assertEqual(data["display"]["id_ohmic"], "5.481 mA")
        self.assertEqual(data["display"]["vds_ohmic"], "5.039 V")
        self.assertEqual(data["display"]["mode"], "Gate Bias")

    def test_ac12_cutoff(self):
        payload = dict(BASE_PAYLOAD, vdd="16V", rd="2k", rs="0", vgg="-9V",
                       idss="10mA", vp="-8V")
        status, data = self.post(payload)
        self.assertEqual(status, 200)
        self.assertEqual(data["region"], "CUTOFF")
        self.assertEqual(data["display"]["idq"], "0.000 mA")
        self.assertTrue(data["warnings"])

    def test_ac10_near_cutoff_warns(self):
        payload = dict(BASE_PAYLOAD, rs="1M")
        status, data = self.post(payload)
        self.assertEqual(status, 200)
        self.assertEqual(data["region"], "SATURATION")
        self.assertEqual(data["display"]["idq"], "3.912 µA")
        self.assertTrue(any("Cutoff" in warning for warning in data["warnings"]))

    def test_unit_variants_give_same_display(self):
        scaled = {
            "idss": "8000uA", "vp": "-4000mV", "vdd": "15000mV",
            "rd": "2000ohm", "rs": "1000ohm", "rg": "1000000ohm", "vgg": "0",
        }
        _, first = self.post(BASE_PAYLOAD)
        _, second = self.post(scaled)
        self.assertEqual(first["display"]["idq"], second["display"]["idq"])
        self.assertEqual(first["qpoint"]["idq"], second["qpoint"]["idq"])

    def test_rg_note_and_gate_rounded(self):
        status, data = self.post(BASE_PAYLOAD)
        self.assertEqual(status, 200)
        self.assertEqual(data["display"]["rg"], "1.000 MΩ")


class TestValidation(WebServerTestCase):
    def test_invalid_vp_returns_400_without_result(self):
        status, data = self.post(dict(BASE_PAYLOAD, vp="4V"))
        self.assertEqual(status, 400)
        self.assertFalse(data["ok"])
        self.assertIn("VP", data["error"])
        self.assertNotIn("qpoint", data)
        self.assertNotIn("display", data)

    def test_negative_rg_returns_400(self):
        status, data = self.post(dict(BASE_PAYLOAD, rg="-1k"))
        self.assertEqual(status, 400)
        self.assertIn("RG", data["error"])

    def test_garbage_number_returns_400_naming_field(self):
        status, data = self.post(dict(BASE_PAYLOAD, idss="abc"))
        self.assertEqual(status, 400)
        self.assertIn("IDSS", data["error"])

    def test_positive_vgg_returns_400(self):
        status, data = self.post(dict(BASE_PAYLOAD, vgg="1V"))
        self.assertEqual(status, 400)
        self.assertIn("VGG", data["error"])

    def test_malformed_json_returns_400(self):
        status, data = self.post_raw("/api/solve", b"{not json")
        self.assertEqual(status, 400)
        self.assertFalse(data["ok"])

    def test_unknown_post_path_returns_404(self):
        status, data = self.post(BASE_PAYLOAD, path="/api/nope")
        self.assertEqual(status, 404)
        self.assertFalse(data["ok"])

    def test_defaults_when_payload_empty(self):
        status, data = self.post({})
        self.assertEqual(status, 200)
        self.assertEqual(data["display"]["idq"], "2.000 mA")
        self.assertEqual(data["region"], "SATURATION")


class TestAnalyzeApi(WebServerTestCase):
    def analyze(self, payload):
        return self.post(payload, path="/api/analyze")

    def test_ee02_jfet_self_bias_reference(self):
        status, data = self.analyze({
            "case_id": "EE02", "device": "jfet", "bias": "self",
            "vdd": "15V", "rd": "2k", "rs": "1k", "rg": "1M",
            "r1": "0", "r2": "0", "vgg": "0",
            "idss": "8mA", "vp": "-4V", "vt": "2V", "k": "1", "vgs": "0",
        })
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["display"]["idq"], "2.000 mA")
        self.assertEqual(data["display"]["vgsq"], "-2.000 V")
        self.assertEqual(data["display"]["vdsq"], "9.000 V")
        self.assertEqual(data["region"], "SATURATION")
        self.assertTrue(data["display"]["res_device_pass"])
        self.assertTrue(data["display"]["res_bias_pass"])

    def test_ee07_emos_fixed_reference(self):
        status, data = self.analyze({
            "case_id": "EE07", "device": "emos", "bias": "fixed",
            "vdd": "15V", "rd": "2k", "rs": "0", "rg": "1M",
            "r1": "0", "r2": "0", "vgg": "4V",
            "idss": "0", "vp": "0", "vt": "2V", "k": "1", "vgs": "0",
        })
        self.assertEqual(status, 200)
        self.assertEqual(data["display"]["idq"], "4.000 mA")
        self.assertEqual(data["display"]["vgsq"], "4.000 V")
        self.assertEqual(data["display"]["vdsq"], "7.000 V")
        self.assertEqual(data["region"], "SATURATION")

    def test_ee09_feedback_reference(self):
        status, data = self.analyze({
            "case_id": "EE09", "device": "emos", "bias": "feedback",
            "vdd": "12V", "rd": "2k", "rs": "0", "rg": "10M",
            "r1": "0", "r2": "0", "vgg": "0",
            "idss": "0", "vp": "0", "vt": "2V", "k": "1", "vgs": "0",
        })
        self.assertEqual(status, 200)
        self.assertEqual(data["display"]["idq"], "4.000 mA")
        self.assertEqual(data["display"]["vdsq"], "4.000 V")
        self.assertEqual(data["region"], "SATURATION")

    def test_invalid_vp_returns_400(self):
        status, data = self.analyze({
            "case_id": "EE02", "device": "jfet", "bias": "self",
            "vdd": "15V", "rd": "2k", "rs": "1k", "rg": "1M",
            "r1": "0", "r2": "0", "vgg": "0",
            "idss": "8mA", "vp": "4V", "vt": "0", "k": "0", "vgs": "0",
        })
        self.assertEqual(status, 400)
        self.assertFalse(data["ok"])
        self.assertIn("VP", data["error"])

    def test_cutoff_e_mos_when_vg_below_vt(self):
        status, data = self.analyze({
            "case_id": "EE07", "device": "emos", "bias": "fixed",
            "vdd": "15V", "rd": "2k", "rs": "0", "rg": "1M",
            "r1": "0", "r2": "0", "vgg": "1V",
            "idss": "0", "vp": "0", "vt": "2V", "k": "1", "vgs": "0",
        })
        self.assertEqual(status, 200)
        self.assertEqual(data["region"], "CUTOFF")
        self.assertEqual(data["display"]["idq"], "0.000 mA")
        self.assertTrue(any("Cutoff" in w for w in data["warnings"]))

    def test_response_has_graph_data(self):
        status, data = self.analyze({"case_id": "EE02"})
        self.assertEqual(status, 200)
        self.assertIn("transfer", data)
        self.assertIn("load_line", data)
        self.assertIn("bias_line", data)
        self.assertEqual(len(data["load_line"]["vds"]), 2)
        self.assertGreater(len(data["transfer"]["vgs"]), 10)


class TestTransferApi(WebServerTestCase):
    def transfer(self, payload):
        return self.post(payload, path="/api/transfer")

    def test_j1_zero_vgs_gives_idss(self):
        status, data = self.transfer({"idss": "8mA", "vp": "-4V", "vgs": "0"})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertFalse(data["cutoff"])
        self.assertAlmostEqual(data["id_a"], 8e-3, places=12)
        self.assertEqual(data["display"]["id"], "8.000 mA")
        self.assertEqual(data["display"]["vgs"], "0.000 V")

    def test_j2_vgs_at_vp_is_cutoff(self):
        status, data = self.transfer({"idss": "8mA", "vp": "-4V", "vgs": "-4V"})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertTrue(data["cutoff"])
        self.assertEqual(data["id_a"], 0.0)
        self.assertEqual(data["display"]["id"], "0.000 mA")

    def test_j3_half_vgs_gives_quarter_idss(self):
        status, data = self.transfer({"idss": "8mA", "vp": "-4V", "vgs": "-2V"})
        self.assertEqual(status, 200)
        self.assertEqual(data["id_a"], 2e-3)
        self.assertEqual(data["display"]["id"], "2.000 mA")
        self.assertEqual(data["display"]["vgs"], "-2.000 V")

    def test_millivolt_variant_gives_same_result(self):
        _, first = self.transfer({"idss": "8mA", "vp": "-4V", "vgs": "-2V"})
        _, second = self.transfer({"idss": "8000uA", "vp": "-4000mV", "vgs": "-2000mV"})
        self.assertEqual(first["display"], second["display"])

    def test_defaults_when_payload_empty(self):
        status, data = self.transfer({})
        self.assertEqual(status, 200)
        self.assertEqual(data["display"]["id"], "8.000 mA")
        self.assertFalse(data["cutoff"])

    def test_vgs_positive_returns_400_naming_vgs(self):
        status, data = self.transfer({"idss": "8mA", "vp": "-4V", "vgs": "1V"})
        self.assertEqual(status, 400)
        self.assertFalse(data["ok"])
        self.assertIn("VGS", data["error"])
        self.assertNotIn("display", data)

    def test_invalid_vp_returns_400(self):
        status, data = self.transfer({"idss": "8mA", "vp": "4V", "vgs": "-2V"})
        self.assertEqual(status, 400)
        self.assertIn("VP", data["error"])

    def test_garbage_vgs_returns_400_naming_vgs(self):
        status, data = self.transfer({"idss": "8mA", "vp": "-4V", "vgs": "abc"})
        self.assertEqual(status, 400)
        self.assertIn("VGS", data["error"])


if __name__ == "__main__":
    unittest.main()
