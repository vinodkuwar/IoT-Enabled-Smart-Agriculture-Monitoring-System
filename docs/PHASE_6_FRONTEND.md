# Phase 6 — React Smart Agriculture Dashboard

**Project:** IoT-Enabled Smart Agriculture Monitoring and Controlling System  
**Frontend Directory:** [frontend/](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend)

---

## 1. Frontend Structure

- [package.json](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/package.json) — React 19, Vite 6, and Recharts dependencies & scripts
- [vite.config.js](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/vite.config.js) — Vite React plugin and dev server configuration (port `5173`)
- [frontend/.env.example](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/.env.example) — Backend URL and node ID configuration template
- [index.html](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/index.html) — HTML entry page
- [src/main.jsx](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/src/main.jsx) — React root mount & stylesheet import
- [src/api.js](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/src/api.js) — Fetch API client for FastAPI endpoints
- [src/App.jsx](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/src/App.jsx) — Polling orchestration (`2.5s` live status/sensors, `10s` history) and cleanup
- **Components (`frontend/src/components/`):**
  - [Header.jsx](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/src/components/Header.jsx) — Title, node ID, backend & MQTT connection badges, last updated timestamp
  - [SensorCards.jsx](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/src/components/SensorCards.jsx) — Soil moisture (`%` + raw ADC), temperature (`°C`), humidity (`%`), and light level (`ADC`)
  - [IrrigationStatus.jsx](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/src/components/IrrigationStatus.jsx) — Pump state, mode, device availability, emergency stop, runtime/cooldown, status detail
  - [PumpControls.jsx](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/src/components/PumpControls.jsx) — `PUMP_ON`, `PUMP_OFF`, `AUTO`, `STOP`, `RESET` buttons with backend response & `503` feedback
  - [HistoryCharts.jsx](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/src/components/HistoryCharts.jsx) — Recharts line charts for soil moisture, temperature, and humidity
  - `CommandHistory.jsx` — polls `GET /api/commands/history` every `10s` and shows command, node, publish status, topic/detail, and timestamp; refreshes immediately after a command
- **Styles:** [dashboard.css](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/src/styles/dashboard.css)

---

## 2. Backend URL Configuration

By default, [src/api.js](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/frontend/src/api.js) calls `http://127.0.0.1:8000` for node `node1`.  
To override either setting, copy `frontend/.env.example` to `frontend/.env`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
VITE_NODE_ID=node1
```

---

## 3. Installation & Startup Commands

1. Install frontend dependencies:
   ```powershell
   cd frontend
   npm install
   ```
2. Start the development server:
   ```powershell
   npm run dev
   ```
   The dashboard runs at `http://localhost:5173`.
3. Create a production bundle:
   ```powershell
   npm run build
   ```

---

## 4. Dashboard Features & API Mapping

- **Header & Connection Status:** Polls `GET /` and `GET /api/status` every `2.5s` to display backend and MQTT connectivity plus last updated time.
- **Sensor Cards:** Polls `GET /api/sensors/latest?node_id=node1` every `2.5s`; displays clean unavailable states if no readings are stored yet or if `sensors_valid` is `false`.
- **Irrigation Status:** Displays `pump_state`, `mode`, `availability`, `emergency_stop`, `runtime_s`, `cooldown_remaining_s`, and `reason` from `/api/status`.
- **Historical Charts:** Polls `GET /api/sensors/history?node_id=node1&limit=30` every `10s`, reverses the newest-first API list into chronological order, formats `recorded_at` timestamps, and handles empty history cleanly.
- **Pump Controls:** Sends `{ "command": "<CMD>", "node_id": "node1" }` to `POST /api/commands`, displays exact backend responses (including HTTP `503` when MQTT is disconnected), disables `PUMP_ON` while Emergency Stop is active, and refreshes status immediately after each command.
- **Command History:** Polls `GET /api/commands/history?node_id=node1&limit=20` every `10s` and after each command; renders an audit table with publish status and failure detail.

---

## 5. What Still Requires Live MQTT & End-to-End Testing

- Running Eclipse Mosquitto (`mosquitto -c mqtt\mosquitto.conf -v`) with `paho-mqtt` installed in the Python environment.
- Running the FastAPI backend (`uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload`) alongside the Wokwi ESP32 simulation (or a physical ESP32) so live telemetry flows from `farm/node1/data` into SQLite and live commands (`PUMP_ON`, `PUMP_OFF`, `AUTO`, `STOP`, `RESET`) round-trip from the React UI to the microcontroller.
