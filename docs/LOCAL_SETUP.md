# Local Setup Guide (Windows)

Follow these steps to clone and run the **IoT-Enabled Smart Agriculture Monitoring and Controlling System** on a Windows laptop.

---

## 1. Prerequisites

- **Python 3.10+** (with `pip`)
- **Node.js 18+** (with `npm`)
- **Eclipse Mosquitto** (optional if testing API/database only with `MQTT_ENABLED=false`, required for local MQTT broker operation)
  - Download from [mosquitto.org/download](https://mosquitto.org/download/) or run `winget install EclipseFoundation.Mosquitto`, and add Mosquitto to your Windows `PATH`.

---

## 2. Clone & Configure Environment Files

```powershell
git clone <your-github-repo-url>
cd "<repo-folder>"

copy .env.example .env
copy frontend\.env.example frontend\.env
```

- Never commit `.env`, `frontend/.env`, or real Wi-Fi/MQTT credentials to GitHub (both are excluded in `.gitignore`).
- For API/database testing without running an MQTT broker, set `MQTT_ENABLED=false` inside `.env`.

---

## 3. Install Dependencies

### Backend (Python)
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r backend\requirements.txt
```

### Frontend (React + Vite)
```powershell
cd frontend
npm install
cd ..
```

---

## 4. Choose Your MQTT Mode

All components use these exact topics:
- `farm/node1/data`
- `farm/node1/status`
- `farm/node1/command`
- `farm/node1/availability`

### Option A — Wokwi Web Simulation (Cloud Broker or Wokwi Private Gateway)
> **Important:** Wokwi runs in your browser/cloud and **cannot connect directly to `localhost` (`127.0.0.1`)** unless you run the Wokwi Private Gateway.

- For temporary classroom/demo testing without a gateway, [wokwi/sketch/sketch.ino](../wokwi/sketch/sketch.ino) defaults to `broker.hivemq.com:1883`.
- Set `MQTT_BROKER_HOST=broker.hivemq.com` and `MQTT_ENABLED=true` in `.env` so your local FastAPI backend connects to the same broker as Wokwi.
- **Security limitation:** Public test brokers like `broker.hivemq.com` are unencrypted and shared publicly—anyone subscribing to `farm/node1/#` can view or send messages. Use them **only** for temporary non-sensitive demonstrations, never for private or production deployments.

### Option B — Local Mosquitto Broker (Physical ESP32 or Wokwi Private Gateway)
1. Set `MQTT_BROKER_HOST=localhost` and `MQTT_ENABLED=true` in `.env`.
2. Update `MQTT_BROKER_HOST` in the ESP32 sketch to your PC's LAN IP (for a physical ESP32 on the same Wi-Fi) or configure the Wokwi Private Gateway.
3. Start Mosquitto in **Terminal 1**:
   ```powershell
   scripts\start_mqtt.bat
   ```
   *(Equivalent to `mosquitto -c "mqtt\mosquitto.conf" -v`.)*

---

## 5. Run the Application (Separate Terminals)

1. **Terminal 1 — MQTT Broker** *(skip if using a public demo broker or `MQTT_ENABLED=false`)*:
   ```powershell
   scripts\start_mqtt.bat
   ```
2. **Terminal 2 — FastAPI Backend** (`http://127.0.0.1:8000`):
   ```powershell
   scripts\start_backend.bat
   ```
   *(Or `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload`.)*
3. **Terminal 3 — React Dashboard** (`http://localhost:5173`):
   ```powershell
   scripts\start_frontend.bat
   ```
   *(Or `cd frontend && npm run dev`.)*
4. **Browser — Open Dashboard:**  
   Visit `http://localhost:5173`.
5. **Wokwi — Start ESP32 Simulation:**
   - Open your Wokwi ESP32 project in Chrome.
   - Load `wokwi/diagram.json`, `wokwi/libraries.txt`, and `wokwi/sketch/sketch.ino`.
   - Click **Start the Simulation** and open Serial Monitor (`115200` baud).

---

## 6. Run Tests Locally

```powershell
scripts\run_tests.bat
```
Or manually:
```powershell
python -m pytest tests -v
cd frontend
npm run build
```

---

## 7. GitHub & Optional Deployment

- Pushing your code to GitHub backs up and shares your source code, **but does not automatically run your backend, database, or frontend website**.
- **Optional Cloud Deployment:**
  1. Host `frontend/` (`npm run build` output in `frontend/dist/`) on Vercel, Netlify, or GitHub Pages with `VITE_API_BASE_URL` pointing to your deployed backend URL.
  2. Host `backend/` on Render, Railway, Fly.io, or a Linux VM with a persistent volume/managed database and authenticated TLS MQTT broker credentials (`MQTT_USERNAME`, `MQTT_PASSWORD`).
