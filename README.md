# Car tracker

- `web/` interface, `server/` VPS server and simulator, `core/` tracker logic in C, `firmware/` ESP32 firmware, `docs/SPEC.md` spec, `hardware/` board and case.

## Try it
Needs Python 3.9+ and OpenSSL on Linux or macOS. Use Chrome or Firefox locally; Safari only keeps the login over HTTPS.

```bash
export DEVICE_KEY=$(openssl rand -hex 32) TTN_SECRET=$(openssl rand -hex 32) API_TOKEN=$(openssl rand -hex 32) WEB_PASSWORD=change-this-password
```

```bash
python3 server/server.py & sleep 1; python3 server/simulate.py
```

Open http://127.0.0.1:8080. Run the tests (needs a C compiler) with `python3 tests/test_server.py`.

## Put it on the VPS
1. Copy this folder to `/opt/car-tracker`.
2. Put your own four values in `/etc/car-tracker.env` as `NAME=value` lines, then `chmod 600` it.
3. Copy `deploy/car-tracker.service` to `/etc/systemd/system/` and run `systemctl enable --now car-tracker`.
4. Install Caddy and use `deploy/Caddyfile` with your domain.
5. Home Assistant: add `homeassistant/car_tracker.yaml` as a package.

The simulator writes to the real history, so don't point it at the live server.
Map tiles come from OpenStreetMap, which can therefore see which area your browser is viewing.
