#!/usr/bin/env python3
"""Car tracker server. Standard library only. Run it behind Caddy, which adds HTTPS."""
import base64, binascii, hashlib, hmac, json, math, os, sqlite3, struct, threading, time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PACKET = struct.Struct("<BBBIIiiBBBBB")
MODES = ["driving", "parked", "parked_low", "alert", "lost"]
FLAGS = ["fix", "untrusted", "ignition", "car_power", "charging", "tamper"]
EXPECTED_S = {"driving": 15, "parked": 7200, "parked_low": 28800, "alert": 1800, "lost": 3600}
MAX_BODY = 65536
MAX_KMH = 300
SESSION_S = 30 * 86400
WEB = Path(__file__).resolve().parent.parent / "web"
PAGES = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css"),
         "/vendor/leaflet.js": ("vendor/leaflet.js", "text/javascript"),
         "/vendor/leaflet.css": ("vendor/leaflet.css", "text/css"),
         "/vendor/afacad.woff2": ("vendor/afacad.woff2", "font/woff2")}
SECURITY = (("X-Content-Type-Options", "nosniff"), ("Cache-Control", "no-store"),
            ("Referrer-Policy", "strict-origin-when-cross-origin"),
            ("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
             "connect-src 'self'; img-src 'self' data: https://tile.openstreetmap.org; "
             "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"))


def decode(raw):
    if len(raw) != PACKET.size or raw[0] != 1 or raw[2] >= len(MODES):
        raise ValueError("bad packet")
    _, flags, mode, seq, ts, lat, lon, speed, hdop, car, cell, pct = PACKET.unpack(raw)
    r = {"seq": seq, "time": ts, "mode": MODES[mode], "speed_kmh": speed, "hdop": hdop / 10,
         "car_v": car / 10 if car else None, "cell_v": round(cell * 0.02, 2), "cell_pct": pct or None}
    r.update({name: bool(flags >> i & 1) for i, name in enumerate(FLAGS)})
    r["lat"], r["lon"] = (lat / 1e7, lon / 1e7) if r["fix"] else (None, None)
    if r["fix"] and not (abs(r["lat"]) <= 90 and abs(r["lon"]) <= 180):
        raise ValueError("bad position")
    return r


def metres(a, b):
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    h = (math.sin((p2 - p1) / 2) ** 2 +
         math.cos(p1) * math.cos(p2) * math.sin(math.radians(b["lon"] - a["lon"]) / 2) ** 2)
    return 12742000 * math.asin(min(1, math.sqrt(h)))


class Store:
    def __init__(self, path):
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS reports("
                        "seq INTEGER PRIMARY KEY, received INTEGER, link TEXT, data TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT)")
        self.db.commit()

    def _rows(self, where="", args=(), limit=1):
        rows = self.db.execute(f"SELECT received, link, data FROM reports {where} "
                               "ORDER BY seq DESC LIMIT ?", (*args, limit)).fetchall()
        return [{**json.loads(d), "received": rx, "link": link} for rx, link, d in rows]

    def add(self, r, link):
        """False if this report already arrived, by either link or as a replay."""
        with self.lock:
            if r["fix"]:
                prev = next((p for p in self._rows("WHERE seq < ?", (r["seq"],), 50)
                             if p["fix"] and not p["untrusted"]), None)
                # 200m allowance covers ordinary GPS error between close reports.
                if prev and metres(prev, r) - 200 > max(1, r["time"] - prev["time"]) * MAX_KMH / 3.6:
                    r["untrusted"] = True
            cur = self.db.execute("INSERT OR IGNORE INTO reports VALUES(?,?,?,?)",
                                  (r["seq"], int(time.time()), link, json.dumps(r)))
            self.db.commit()
            return cur.rowcount == 1

    def latest(self):
        with self.lock:
            rows = self._rows(limit=500)
            pending = self.db.execute("SELECT 1 FROM kv WHERE k='clear'").fetchone() is not None
            lost = self._lost()
        if not rows:
            return None
        now, last = time.time(), rows[0]
        good = next((r for r in rows if r["fix"] and not r["untrusted"]), None)
        heard = max(r["received"] for r in rows)
        return {**last, "silent": now - heard > max(300, 1.5 * EXPECTED_S[last["mode"]]),
                "last_heard": heard,
                "clear_pending": pending and last["mode"] == "alert", "lost_wanted": lost,
                "trusted": good and {k: good[k] for k in ("lat", "lon", "time", "link")}}

    def history(self, limit, since=0):
        with self.lock:
            return self._rows("WHERE json_extract(data, '$.time') >= ?", (since,), limit)

    def _lost(self):
        return self.db.execute("SELECT 1 FROM kv WHERE k='lost'").fetchone() is not None

    def lost(self):
        with self.lock:
            return self._lost()

    def set_lost(self, on):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO kv VALUES('lost','1')" if on else "DELETE FROM kv WHERE k='lost'")
            self.db.commit()

    def set_clear(self):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO kv VALUES('clear','1')")
            self.db.commit()

    def pending_clear(self, mode):
        """Repeat the command until the tracker reports it is no longer in alert."""
        with self.lock:
            if not self.db.execute("SELECT 1 FROM kv WHERE k='clear'").fetchone():
                return False
            if mode == "alert":
                return True
            self.db.execute("DELETE FROM kv WHERE k='clear'")
            self.db.commit()
            return False


def make_server(store, device_key, ttn_secret, api_token, web_password, host="127.0.0.1", port=8080):
    session_key = hashlib.sha256(b"session" + device_key + web_password.encode()).digest()
    fails, fail_lock = [], threading.Lock()

    def sign(expiry):
        return f"{expiry}." + hmac.new(session_key, str(expiry).encode(), hashlib.sha256).hexdigest()

    class Handler(BaseHTTPRequestHandler):
        timeout = 15

        def log_message(self, *a):
            pass  # never log positions or tokens

        def reply(self, code, obj, headers=()):
            body = json.dumps(obj, separators=(",", ":")).encode()
            self.send_response(code)
            for k, v in (("Content-Type", "application/json"), ("Content-Length", str(len(body))), *SECURITY, *headers):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def secret_ok(self, header, want):
            return hmac.compare_digest((self.headers.get(header) or "").encode(), want.encode())

        def signed_in(self):
            """An API token (Home Assistant) or a browser session."""
            if self.secret_ok("Authorization", "Bearer " + api_token):
                return True
            try:
                value = SimpleCookie(self.headers.get("Cookie") or "")["session"].value
                expiry = int(value.split(".")[0])
            except (KeyError, ValueError, CookieError):
                return False
            # Browsers cannot send this header cross-site without permission, so it blocks forged requests.
            ours = self.command == "GET" or self.headers.get("X-Requested-By") == "tracker"
            return ours and expiry > time.time() and hmac.compare_digest(value.encode(), sign(expiry).encode())

        def login(self, raw):
            with fail_lock:
                fails[:] = [t for t in fails if t > time.time() - 60]
                if len(fails) >= 5:
                    return self.reply(429, {"error": "too many attempts"})
                if not hmac.compare_digest(str(json.loads(raw)["password"]).encode(), web_password.encode()):
                    fails.append(time.time())
                    return self.reply(401, {"error": "wrong password"})
            self.reply(200, {"ok": True}, [("Set-Cookie", f"session={sign(int(time.time()) + SESSION_S)}; Path=/; "
                                            f"Max-Age={SESSION_S}; HttpOnly; Secure; SameSite=Strict")])

        def body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 <= n <= MAX_BODY:
                raise ValueError("bad length")
            return self.rfile.read(n)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path in PAGES:
                name, kind = PAGES[url.path]
                data = (WEB / name).read_bytes()
                self.send_response(200)
                for k, v in (("Content-Type", kind), ("Content-Length", str(len(data))), *SECURITY):
                    self.send_header(k, v)
                self.end_headers()
                return self.wfile.write(data)
            if not self.signed_in():
                return self.reply(401, {"error": "unauthorised"})
            if url.path == "/v1/latest":
                r = store.latest()
                return self.reply(200, r) if r else self.reply(404, {"error": "no reports yet"})
            if url.path == "/v1/history":
                try:
                    q = parse_qs(url.query)
                    limit, since = (int(q.get(k, [d])[0]) for k, d in (("limit", 500), ("since", 0)))
                except ValueError:
                    return self.reply(400, {"error": "bad limit"})
                return self.reply(200, store.history(max(1, min(limit, 5000)), since))
            self.reply(404, {"error": "not found"})

        def do_POST(self):
            try:
                raw = self.body()
                if self.path == "/v1/uplink":
                    sig = hmac.new(device_key, b"up" + raw, hashlib.sha256).hexdigest()
                    if not self.secret_ok("X-Signature", sig):
                        return self.reply(401, {"error": "unauthorised"})
                    r = decode(raw)
                    new = store.add(r, "wifi" if self.headers.get("X-Link") == "wifi" else "4g")
                    # Signed with the sequence number, so an old reply cannot be replayed.
                    clear, lost = store.pending_clear(r["mode"]) and new, store.lost()
                    msg = b"down" + struct.pack("<I", r["seq"]) + b"%d" % (clear + 2 * lost)
                    return self.reply(200, {"new": new, "clear_alert": clear, "lost": lost},
                                      [("X-Signature", hmac.new(device_key, msg, hashlib.sha256).hexdigest())])
                if self.path == "/v1/ttn":
                    if not self.secret_ok("X-Webhook-Secret", ttn_secret):
                        return self.reply(401, {"error": "unauthorised"})
                    b64 = json.loads(raw)["uplink_message"]["frm_payload"]
                    return self.reply(200, {"new": store.add(decode(base64.b64decode(b64, validate=True)), "lorawan")})
                if self.path == "/v1/login":
                    return self.login(raw)
                if self.path == "/v1/logout":
                    return self.reply(200, {"ok": True}, [("Set-Cookie", "session=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Strict")])
                if self.path == "/v1/clear-alert":
                    if not self.signed_in():
                        return self.reply(401, {"error": "unauthorised"})
                    store.set_clear()
                    return self.reply(200, {"ok": True})
                if self.path == "/v1/lost":
                    if not self.signed_in():
                        return self.reply(401, {"error": "unauthorised"})
                    on = json.loads(raw)["on"]
                    if not isinstance(on, bool):
                        raise ValueError("on must be true or false")
                    store.set_lost(on)
                    return self.reply(200, {"ok": True})
            except (ValueError, KeyError, TypeError, OverflowError, binascii.Error):
                return self.reply(400, {"error": "bad request"})
            self.reply(404, {"error": "not found"})

    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    key = bytes.fromhex(os.environ["DEVICE_KEY"])
    ttn, api, web = (os.environ[k] for k in ("TTN_SECRET", "API_TOKEN", "WEB_PASSWORD"))
    if len(key) != 32 or min(len(ttn), len(api)) < 32:
        raise SystemExit("DEVICE_KEY must be 64 hex characters; TTN_SECRET and API_TOKEN at least 32 characters")
    if len(web) < 12:
        raise SystemExit("WEB_PASSWORD must be at least 12 characters")
    srv = make_server(Store(os.environ.get("DB_PATH", "tracker.db")), key, ttn, api, web,
                      os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8080")))
    print(f"listening on {srv.server_address[0]}:{srv.server_address[1]}", flush=True)
    srv.serve_forever()
