#!/usr/bin/env python3
"""Make a year or more of daily Find My keys. Run it at home, not on the VPS.

fmkeys.bin goes on the tracker and holds public keys only. find-my-private.json can decrypt the car's
location, so keep it at home and back it up. Needs: pip install cryptography"""
import argparse, base64, hashlib, json, os, struct, time
from cryptography.hazmat.primitives.asymmetric import ec

a = argparse.ArgumentParser()
a.add_argument("--days", type=int, default=800)
a.add_argument("--out", default=".")
o = a.parse_args()
if not 1 <= o.days <= 2047:
    raise SystemExit("--days must be 1 to 2047")
start, public, private = int(time.time()) // 86400, b"", []
for i in range(o.days):
    k = ec.generate_private_key(ec.SECP224R1())
    x = k.public_key().public_numbers().x.to_bytes(28, "big")
    public += x
    private.append({"day": start + i, "private_key": base64.b64encode(k.private_numbers().private_value.to_bytes(28, "big")).decode(),
                    "hashed_key": base64.b64encode(hashlib.sha256(x).digest()).decode()})


def write(name, data):  # never replace a key file, because old locations need it
    with os.fdopen(os.open(os.path.join(o.out, name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(data)


write("find-my-private.json", json.dumps({"start_day": start, "keys": private}).encode())
write("fmkeys.bin", b"FMK1" + struct.pack("<II", start, o.days) + public)
print(f"{o.days} daily keys. Flash fmkeys.bin at 0x12000. Keep find-my-private.json at home.")
