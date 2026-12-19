# IoT-Enabled Smart Agriculture Monitoring and Controlling System

An end-to-end IoT smart agriculture project combining an **ESP32** (Wokwi-simulated or physical), **Eclipse Mosquitto (MQTT)**, a **FastAPI + SQLite** backend, and a **React + Recharts** web dashboard for live monitoring, historical charting, and safety-first automatic/remote irrigation control.

---

## System Architecture

```text
+-----------------------+       MQTT (1883)       +---------------------------+
|  ESP32 / Wokwi Node   | <---------------------> |   Mosquitto MQTT Broker   |
|  (GPIO34/35/4/25/26)  |   farm/node1/data       |   (Local or Gateway)      |
+-----------------------+   farm/node1/status     +-------------+-------------+
                            farm/node1/command                  |
                            farm/node1/availability             | Paho MQTT
                                                                v
+-----------------------+     HTTP REST (8000)    +---------------------------+
|  React + Vite UI      | <---------------------> |  FastAPI Backend + SQLite |
|  (Recharts Dashboard) |                         |  (backend/ + database/)   |
+-----------------------+                         +---------------------------+
```

---

## Hardware & Pin Mapping

| Component | ESP32 Pin | Role |
| :--- | :---: | :--- |
| Soil Moisture Sensor / Potentiometer | `GPIO34` | Analog moisture input (`ADC1_CH6`, 12-bit `0–4095`) |
| DHT22 Sensor | `GPIO4` | Temperature (°C) and humidity (%) |
| LDR Light Sensor | `GPIO35` | Analog light level (`ADC1_CH7`, 12-bit `0–4095`) |
| Relay Module (`IN`) | `GPIO25` | Water pump relay control (Active-HIGH in Wokwi default `npn`) |
| Pump Indicator LED | `GPIO26` | Mirrors pump state (`ON` = irrigating, `OFF` = idle) |

### Safety & Hardware Notes
- **Firmware safety built in:** Pump starts `OFF` at boot, enforces a **10-second max continuous runtime**, a **5-second minimum OFF cooldown**, **invalid-sensor cutoff**, **hysteresis** (`35%` dry / `65%` wet simulation defaults), and **Emergency Stop** (`STOP`/`RESET`) priority. Irrigation continues safely even if Wi-Fi or MQTT disconnects.
- **Calibration required:** Default soil thresholds (`35%` / `65%`) and `SOIL_SENSOR_INVERTED` are tuned for Wokwi simulation and must be calibrated before using real soil moisture hardware.
- **Safe electrical wiring:** Never power a physical pump directly from an ESP32 GPIO pin. Always drive a physical low-voltage DC pump through a relay/MOSFET module using a separate, appropriately rated DC power supply (do not wire mains AC voltage without qualified electrical supervision).

---

## Project Structure

```text
├── backend/            # FastAPI REST API, Pydantic validation, Paho MQTT client
├── database/           # SQLite schema and parameterized database helpers
├── docs/               # Phase documentation, local setup guide, and test results
├── firmware/           # Reference circuit file
├── frontend/           # React + Vite + Recharts dashboard (live data, charts, command history)
├── mqtt/               # Mosquitto configuration and MQTT topic documentation
├── scripts/            # Windows helper scripts (.bat) for local startup and testing
├── tests/              # Automated Python tests (irrigation safety, MQTT schemas, FastAPI/DB)
├── wokwi/              # Wokwi circuit (diagram.json), libraries.txt, and ESP32 sketch
├── .env.example        # Environment variable template (placeholders only)
└── .gitignore          # Excludes secrets, venvs, node_modules, builds, and runtime DBs
```

---

## Quick Start (Windows)

See [LOCAL_SETUP.md](docs/LOCAL_SETUP.md) for full step-by-step instructions.

1. **Configure environment templates:**
   ```powershell
   copy .env.example .env
   copy frontend\.env.example frontend\.env
   ```
2. **Install Python backend dependencies:**
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r backend\requirements.txt
   ```
3. **Install React frontend dependencies:**
   ```powershell
   cd frontend
   npm install
   cd ..
   ```
4. **Run the components in separate terminals (or use `scripts\*.bat`):**
   - **Terminal 1 (MQTT Broker — optional if using `MQTT_ENABLED=false`):** `scripts\start_mqtt.bat`
   - **Terminal 2 (FastAPI Backend):** `scripts\start_backend.bat` (`http://127.0.0.1:8000`)
   - **Terminal 3 (React Dashboard):** `scripts\start_frontend.bat` (`http://localhost:5173`)
   - **Wokwi Simulation:** Open [wokwi/diagram.json](wokwi/diagram.json), [wokwi/libraries.txt](wokwi/libraries.txt), and [wokwi/sketch/sketch.ino](wokwi/sketch/sketch.ino) in Wokwi.

---

## Verification & Documentation

- [docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md) — Step-by-step local setup, Wokwi vs. local Mosquitto guide, and deployment notes
- [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) — Exact automated test, build, and live check results
- [mqtt/topics.md](mqtt/topics.md) — MQTT topics (`farm/node1/*`) and JSON payloads
- [docs/PHASE_4_MQTT.md](docs/PHASE_4_MQTT.md), [docs/PHASE_5_BACKEND.md](docs/PHASE_5_BACKEND.md), [docs/PHASE_6_FRONTEND.md](docs/PHASE_6_FRONTEND.md)

---

## GitHub & Hosting Note

Pushing this repository to GitHub stores and versions the source code — **it does not automatically host a live website, backend API, or MQTT broker**. To host online (optional), deploy the `frontend/` static build to a host like Vercel/Netlify/GitHub Pages, deploy `backend/` to a Python host (e.g., Render, Railway, or a VPS), and connect both to a secured TLS/authenticated MQTT broker.
