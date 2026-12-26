#!/usr/bin/env python3
"""Fake a day (commute, LoRaWAN fallback, drive home, theft) to test without hardware."""
import argparse, base64, hashlib, hmac, json, math, os, struct, time, urllib.request

P = struct.Struct("<BBBIIiiBBBBB")
a = argparse.ArgumentParser()
a.add_argument("--url", default="http://127.0.0.1:8080")
a.add_argument("--no-theft", action="store_true")
a.add_argument("--lat", type=float, default=51.5007)
a.add_argument("--lon", type=float, default=-0.1246)
o = a.parse_args()
key, ttn, now = bytes.fromhex(os.environ["DEVICE_KEY"]), os.environ["TTN_SECRET"], int(time.time())
seq = (now - 1_700_000_000) * 20 % 2**32
DRIVING, PARKED, ALERT = 0, 1, 3


def send(ts, mode, lat, lon, speed, car, lora=False):
    global seq
    seq += 1
    flags = 0b11101 if mode == DRIVING else 0b01001
    raw = P.pack(1, flags, mode, seq, ts, round(lat * 1e7), round(lon * 1e7), speed, 9, car, 166, 0)
    if lora:
        path, headers = "/v1/ttn", {"X-Webhook-Secret": ttn}
        raw = json.dumps({"uplink_message": {"frm_payload": base64.b64encode(raw).decode()}}).encode()
    else:
        path, headers = "/v1/uplink", {"X-Signature": hmac.new(key, b"up" + raw, hashlib.sha256).hexdigest()}
    urllib.request.urlopen(urllib.request.Request(o.url + path, raw, headers), timeout=15).close()


def road(f):  # a wiggly 5km route, f from 0 to 1
    return o.lat + .034 * f + .004 * math.sin(f * 9), o.lon + .045 * f + .005 * math.sin(f * 14)


def drive(start, minutes, back=False):
    n = minutes * 4
    for i in range(n + 1):
        f = 1 - i / n if back else i / n
        send(start + i * 15, DRIVING, *road(f), round(32 + 14 * math.sin(i / 3)), 142, lora=.4 < f < .6 and i % 4 == 0)


def park(start, until, f, car):  # hourly check-ins
    for t in range(start, until, 3600):
        send(t, PARKED, *road(f), 0, car)


drive(now - 20 * 3600, 14)
park(now - 20 * 3600 + 900, now - 11 * 3600, 1, 127)
drive(now - 11 * 3600, 17, back=True)
park(now - 11 * 3600 + 1080, now - 5 * 3600, 0, 127)
drive(now - 5 * 3600, 12)
park(now - 5 * 3600 + 780, now - 600, 1, 126)
if not o.no_theft:
    for i in range(21):
        send(now - 600 + i * 30, ALERT, *(v + d * i for v, d in zip(road(1), (.0009, .0004))), 30, 125)
print("Sent a simulated day")
