# Phase 5 — FastAPI Backend and SQLite Database

**Project:** IoT-Enabled Smart Agriculture Monitoring and Controlling System  
**Backend Entry Point:** [main.py](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/backend/main.py)  
**Database Layer:** [db.py](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/database/db.py) | [schema.sql](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/database/schema.sql)

---

## 1. Installation

1. Install Python dependencies from [requirements.txt](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/backend/requirements.txt):
   ```powershell
   pip install -r backend\requirements.txt
   ```
2. Copy [.env.example](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/.env.example) to `.env` and configure your MQTT broker settings (`MQTT_BROKER_HOST`, `MQTT_BROKER_PORT`, optional `MQTT_USERNAME` / `MQTT_PASSWORD`).

---

## 2. Starting the Backend Server

Ensure Mosquitto (or your configured MQTT broker) is running, then launch Uvicorn from the project root:

```powershell
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

- Interactive Swagger API docs: `http://localhost:8000/docs`
- SQLite database file is created and initialized automatically on startup at `database/smart_agri.db` (configurable via `DATABASE_PATH`).
- CORS is enabled for local React servers (`http://localhost:3000`, `http://localhost:5173`, `http://127.0.0.1:3000`, `http://127.0.0.1:5173`).

---

## 3. SQLite Database Structure

All queries in [db.py](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/database/db.py) use parameterized SQL placeholders (`?`).

1. **`sensor_readings`**: Stores each telemetry packet received on `farm/node1/data` (`node_id`, `soil_raw`, `soil_moisture`, `temperature`, `humidity`, `light_level`, `sensors_valid`, `pump_state`, `mode`, `emergency_stop`, `uptime_s`, `recorded_at`).
2. **`device_status`**: Stores current state per node (`node_id`, `availability`, `pump_state`, `led_state`, `mode`, `emergency_stop`, `reason`, `runtime_s`, `cooldown_remaining_s`, latest cached readings, `updated_at`).
3. **`command_history`**: Audit log of remote commands sent via `POST /api/commands` (`node_id`, `command`, `topic`, `source`, `published`, `status_message`, `created_at`).

---

## 4. API Endpoints

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Health check (database status, MQTT connection status, UTC timestamp) |
| `GET` | `/api/status` | Current pump/device status, availability, and latest sensor reading |
| `GET` | `/api/sensors/latest` | Most recent reading from `sensor_readings` |
| `GET` | `/api/sensors/history?limit=50` | Historical readings (`limit` between `1` and `500`) |
| `POST` | `/api/commands` | Validate and publish `PUMP_ON`, `PUMP_OFF`, `AUTO`, `STOP`, or `RESET` to `farm/node1/command` |
| `GET` | `/api/commands/history?limit=20` | Recent command history (`limit` between `1` and `100`) |

---

## 5. Example Requests

### Health Check
```powershell
curl http://localhost:8000/
```

### Get Current Status
```powershell
curl http://localhost:8000/api/status
```

### Get Sensor History
```powershell
curl "http://localhost:8000/api/sensors/history?limit=10"
```

### Send Remote Command
```powershell
curl -X POST http://localhost:8000/api/commands ^
  -H "Content-Type: application/json" ^
  -d "{\"command\":\"PUMP_ON\",\"node_id\":\"node1\"}"
```
