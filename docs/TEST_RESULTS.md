# Test & Verification Results

This document records the exact checks executed on the project and separates automated unit/integration tests, build checks, live runtime checks, and tests not yet executed locally.

---

## 1. Automated Tests Passed

Command:
```powershell
python -m pytest tests -v
```

Result: **26 passed, 0 failed** (1 Starlette `httpx2` deprecation warning).

| Test Suite | Tests | Scope Verified |
| :--- | :---: | :--- |
| [test_phase3_irrigation.py](../tests/test_phase3_irrigation.py) | 8 passed | Wokwi file existence, `diagram.json` pinout & `npn` active-HIGH relay polarity, `libraries.txt`, `sketch.ino` pins/safety/delimiters, hysteresis thresholds, 10s max runtime, 5s cooldown, invalid sensor cutoff, emergency stop latch/reset |
| [test_phase4_mqtt.py](../tests/test_phase4_mqtt.py) | 9 passed | MQTT config/topics/env files, `PubSubClient` library, all 4 `farm/node1/*` topics, placeholder credentials only, JSON telemetry & status schemas (`null` on `NaN`), remote `PUMP_ON`/`PUMP_OFF`/`AUTO`/`STOP`/`RESET` safety rules |
| [test_phase5_backend.py](../tests/test_phase5_backend.py) | 5 passed | SQLite table creation (`sensor_readings`, `device_status`, `command_history`), `GET /` health & no-secrets check, MQTT telemetry/status/availability insertion & `/api/status` + `/api/sensors/latest` + `/api/sensors/history` retrieval, invalid payload rejection (`422` & ignored malformed JSON), mocked MQTT `POST /api/commands` & graceful `503` when disconnected |
| [test_improvements.py](../tests/test_improvements.py) | 4 passed | MQTT topic defaults derived from `MQTT_NODE_ID`, invalid broker port fallback, `node_id` topic-injection rejection, telemetry refresh of `availability`, and `GET /api/commands/history` audit output |

---

## 2. Build Checks Passed

Command:
```powershell
cd frontend
npm run build
```

Result: **Succeeded** (`vite v6.4.6`, 452 modules transformed, built in `5.77s`):
- `dist/index.html` (`0.43 kB`)
- `dist/assets/index-SnXQ39Ly.css` (`5.09 kB`)
- `dist/assets/index-DEi0toDZ.js` (`646.35 kB` — Vite emits an informational >500 kB chunk-size notice due to Recharts)

---

## 3. Live Integration Tests Passed

### FastAPI + SQLite Startup & HTTP Endpoint Probe (`MQTT_ENABLED=false`)
Started Uvicorn locally (`python -m uvicorn backend.main:app --host 127.0.0.1 --port 8011`) against a temporary SQLite database and probed endpoints via HTTP:
- `GET /` → `200 OK` (`database_ready: true`, `mqtt_connected: false`, `mqtt_status: "MQTT disabled via configuration"`)
- `GET /api/status` → `200 OK`
- `GET /api/sensors/latest` → `200 OK` (`has_data: false`, `reading: null`)
- `GET /api/sensors/history` → `200 OK` (`count: 0`, `readings: []`)
- `GET /api/commands/history` → `200 OK` (`count: 0`, `commands: []`)

---

## 4. Tests Not Performed and Why

| Test | Status | Reason Not Performed |
| :--- | :--- | :--- |
| Live MQTT broker round-trip (`mosquitto` + `paho-mqtt`) | Not run | `paho-mqtt` is installed, but no Mosquitto broker is running in this environment |
| ESP32 firmware compilation (`arduino-cli` / PlatformIO) | Not run | Neither `arduino-cli` nor `pio` is installed on `PATH` |
| Wokwi ESP32 browser simulation | Not run | Chrome DevTools remote debugging is not enabled/connected for the open Wokwi tab |
| Live browser React ↔ FastAPI ↔ MQTT end-to-end test | Not run | Requires running Mosquitto, `paho-mqtt`, FastAPI, React dev server, and Wokwi simultaneously |
