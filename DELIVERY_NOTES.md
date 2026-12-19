# Delivery Notes

## Verified in this environment (2026-12-18)
- Python regression suite: **26 passed, 0 failed** (`python -m pytest tests -v`).
- Frontend production build: **succeeded** (`npm run build`, 452 modules).
- Live FastAPI smoke test with `MQTT_ENABLED=false`: `GET /`, `/api/status`,
  `/api/sensors/latest`, `/api/sensors/history`, `/api/commands/history` all returned 200.
- `POST /api/commands` while MQTT is disabled returned the expected 503 and recorded the
  attempt in `command_history`; the history endpoint then returned the record.

## What was changed during completion
- Added a dashboard **Command History** panel backed by `GET /api/commands/history`.
- Fixed `requestJson()` header merging, post-command refresh abort handling, and
  unavailable-state text on temperature/humidity cards.
- MQTT topic defaults now follow `MQTT_NODE_ID`; invalid `MQTT_BROKER_PORT` values fall
  back to 1883 instead of crashing startup.
- Reject unsafe `node_id` values that could inject MQTT topic wildcards.
- Incoming telemetry now refreshes device `availability` to `online`.
- `start_backend.bat` honours `BACKEND_HOST` / `BACKEND_PORT`; Vite dev server uses `strictPort`.

## Known limitations (not fixable/verifiable offline)
- No Mosquitto broker, physical ESP32, or Wokwi browser session was available, so live
  MQTT round-trip and end-to-end device control were not executed here.
- The Arduino sketch was not compiled (no `arduino-cli`/PlatformIO); firmware tests are
  source-level/simulated-logic checks.
- Soil thresholds are Wokwi simulation defaults and require calibration for real sensors.
- Firmware is single-node (`node1`); multi-node topics are not fully supported end-to-end.
- Local broker config allows anonymous clients and commands are published with QoS 0.
  Add TLS/authentication and acknowledgements before any production use.

## Install & run
See `README.md` and `docs/LOCAL_SETUP.md`. In short:
1. `python -m venv .venv` and `pip install -r backend/requirements.txt`
2. `cd frontend && npm install`
3. `scripts\start_mqtt.bat` (optional), `scripts\start_backend.bat`, `scripts\start_frontend.bat`
4. `scripts\run_tests.bat` for the full regression suite and frontend build.
