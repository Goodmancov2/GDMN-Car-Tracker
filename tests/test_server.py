import base64, hashlib, hmac, json, struct, subprocess, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))
import server as S

KEY, TTN, API = b"k" * 32, "t" * 32, "a" * 32
AUTH = {"Authorization": "Bearer " + API}


def pkt(seq, mode=0, flags=9, lat=51.5, lon=-0.12, ts=None):
    return S.PACKET.pack(1, flags, mode, seq, ts or int(time.time()), round(lat * 1e7), round(lon * 1e7), 30, 9, 126, 165, 0)


class T(unittest.TestCase):
    def setUp(self):
        self.store = S.Store(":memory:")
        self.srv = S.make_server(self.store, KEY, TTN, API, "correct horse battery", port=0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close(); self.store.db.close()

    def call(self, path, body=None, headers=()):
        req = urllib.request.Request(f"http://127.0.0.1:{self.srv.server_port}{path}", body, dict(headers))
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r), r.headers
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.load(e), e.headers

    def up(self, raw, key=KEY):
        return self.call("/v1/uplink", raw, {"X-Signature": hmac.new(key, b"up" + raw, hashlib.sha256).hexdigest()})

    def test_c_and_python_agree(self):
        with tempfile.TemporaryDirectory() as d:
            exe = d + "/t"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined",
                            ROOT / "tests/test_core.c", ROOT / "core/tracker.c", "-o", exe], check=True)
            r = S.decode(bytes.fromhex(subprocess.check_output([exe], text=True)))
        self.assertEqual((r["seq"], r["time"], r["lat"], r["lon"], r["car_v"], r["cell_v"], r["ignition"]),
                         (70000, 1798243200, 51.5007, -0.1246, 14.2, 3.34, True))

    def test_gps_and_beacon_code(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined",
                            ROOT / "tests/test_nmea.c", ROOT / "core/nmea.c", "-lm", "-o", d + "/t"], check=True)
            subprocess.run([d + "/t"], check=True)

    def test_firmware_against_a_pretend_car(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["cc", "-std=gnu11", "-O1", "-Wall", "-Wextra", "-Werror", "-Wno-clobbered", "-fsanitize=address,undefined",
                            "-I", ROOT / "tests/fake", "-I", ROOT / "core", ROOT / "tests/test_firmware.c", ROOT / "firmware/main/main.c",
                            ROOT / "core/tracker.c", ROOT / "core/nmea.c", "-lm", "-o", d + "/t"], check=True)
            out = subprocess.run([d + "/t"], capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stdout[-2000:] + out.stderr[-2000:])

    def test_auth(self):
        self.assertEqual(self.up(pkt(1), b"x" * 32)[0], 401)
        self.assertEqual(self.call("/v1/latest")[0], 401)
        self.assertEqual(self.call("/v1/clear-alert", b"")[0], 401)
        self.assertEqual(self.call("/v1/ttn", b"{}")[0], 401)
        self.assertEqual(self.call("/v1/latest", headers=AUTH)[0], 404)

    def test_same_report_on_both_links_and_order(self):
        body = json.dumps({"uplink_message": {"frm_payload": base64.b64encode(pkt(5)).decode()}}).encode()
        self.assertTrue(self.call("/v1/ttn", body, {"X-Webhook-Secret": TTN})[1]["new"])
        self.assertFalse(self.up(pkt(5))[1]["new"])
        self.up(pkt(4))  # late arrival must not become the latest
        self.assertEqual(self.call("/v1/latest", headers=AUTH)[1]["seq"], 5)

    def test_bad_input(self):
        self.assertEqual(self.up(b"junk")[0], 400)
        self.assertEqual(self.up(pkt(1, lat=95))[0], 400)
        self.assertEqual(self.call("/v1/ttn", b"[]", {"X-Webhook-Secret": TTN})[0], 400)

    def test_jump_is_untrusted(self):
        now = int(time.time())
        self.up(pkt(1, ts=now)); self.up(pkt(2, lat=48.8, lon=2.3, ts=now + 60))
        r = self.call("/v1/latest", headers=AUTH)[1]
        self.assertTrue(r["untrusted"]); self.assertEqual(r["trusted"]["lat"], 51.5)

    def test_clear_repeats_until_done(self):
        self.up(pkt(1, mode=3)); self.call("/v1/clear-alert", b"", AUTH)
        _, r, h = self.up(pkt(2, mode=3))
        self.assertTrue(r["clear_alert"])
        self.assertEqual(h["X-Signature"], hmac.new(KEY, b"down" + struct.pack("<I", 2) + b"1", hashlib.sha256).hexdigest())
        self.assertTrue(self.up(pkt(3, mode=3))[1]["clear_alert"])
        self.assertFalse(self.up(pkt(4, mode=1))[1]["clear_alert"])
        self.assertFalse(self.up(pkt(5, mode=3))[1]["clear_alert"])

    def test_lost_mode(self):
        self.up(pkt(1, mode=1))
        self.assertEqual(self.call("/v1/lost", b'{"on":true}')[0], 401)
        self.assertEqual(self.call("/v1/lost", b'{"on":1}', AUTH)[0], 400)
        self.assertEqual(self.call("/v1/lost", b'{"on":true}', AUTH)[0], 200)
        self.assertTrue(self.call("/v1/latest", headers=AUTH)[1]["lost_wanted"])
        _, r, h = self.up(pkt(2, mode=1))
        self.assertTrue(r["lost"])
        self.assertEqual(h["X-Signature"], hmac.new(KEY, b"down" + struct.pack("<I", 2) + b"2", hashlib.sha256).hexdigest())
        self.assertTrue(self.up(pkt(2, mode=1))[1]["lost"])  # a retry still learns it
        self.assertTrue(self.up(pkt(3, mode=4))[1]["lost"])  # stays on
        self.call("/v1/lost", b'{"on":false}', AUTH)
        self.assertFalse(self.up(pkt(4, mode=4))[1]["lost"])

    def test_unmeasured_values(self):
        r = S.decode(S.PACKET.pack(1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 200, 0))
        self.assertIsNone(r["car_v"]); self.assertIsNone(r["cell_pct"])

    def test_web_login(self):
        page = urllib.request.urlopen(f"http://127.0.0.1:{self.srv.server_port}/")
        self.assertIn("script-src 'self'", page.headers["Content-Security-Policy"]); page.close()
        self.up(pkt(1))
        code, _, h = self.call("/v1/login", b'{"password":"correct horse battery"}')
        self.assertEqual(code, 200)
        c = {"Cookie": h["Set-Cookie"].split(";")[0]}
        self.assertEqual(self.call("/v1/latest", headers=c)[0], 200)
        self.assertEqual(self.call("/v1/clear-alert", b"", c)[0], 401)  # forged cross-site post
        self.assertEqual(self.call("/v1/clear-alert", b"", {**c, "X-Requested-By": "tracker"})[0], 200)
        self.assertEqual(self.call("/v1/latest", headers={"Cookie": c["Cookie"].replace("session=", "session=9")})[0], 401)
        for _ in range(5):
            self.assertEqual(self.call("/v1/login", b'{"password":"no"}')[0], 401)
        self.assertEqual(self.call("/v1/login", b'{"password":"correct horse battery"}')[0], 429)
        self.assertEqual(self.call("/../server/server.py", headers=AUTH)[0], 404)

    def test_history_since(self):
        now = int(time.time()); self.up(pkt(1, ts=now - 900)); self.up(pkt(2, ts=now))
        self.assertEqual([r["seq"] for r in self.call(f"/v1/history?since={now - 60}", headers=AUTH)[1]], [2])

    def test_silent(self):
        self.up(pkt(1)); self.assertFalse(self.store.latest()["silent"])
        self.store.db.execute("UPDATE reports SET received = received - 400")
        self.assertTrue(self.store.latest()["silent"])


unittest.main()
