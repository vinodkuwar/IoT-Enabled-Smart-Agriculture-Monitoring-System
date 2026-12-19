# IoT-Enabled Smart Agriculture Monitoring and Controlling System

![Project](https://img.shields.io/badge/Project-Smart%20Agriculture-2E7D32)
![ESP32](https://img.shields.io/badge/Hardware-ESP32-E7352C)
![MQTT](https://img.shields.io/badge/Protocol-MQTT-660099)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688)
![React](https://img.shields.io/badge/Frontend-React-61DAFB)

An end-to-end IoT system for monitoring soil moisture, temperature, humidity, and light levels, while providing automatic and remote irrigation control. The project combines an ESP32, MQTT communication, a FastAPI and SQLite backend, and a React dashboard.

---

## Project Overview

The system measures environmental conditions and publishes telemetry to an MQTT broker. A FastAPI backend receives the data, stores readings in SQLite, exposes REST APIs, and forwards irrigation commands to the ESP32. The React dashboard presents live readings, historical charts, device status, pump controls, and command history.

The implementation includes safety-first irrigation behavior such as pump-off startup, maximum runtime limits, cooldown protection, sensor validation, and emergency stop priority.

## Key Features

| Feature | Description |
| :--- | :--- |
| Live sensor monitoring | Soil moisture, temperature, humidity, and light readings |
| MQTT telemetry | ESP32 data published through structured MQTT topics |
| Remote pump control | Pump ON, Pump OFF, Auto, Stop, and Reset commands |
| Automatic irrigation | Sensor-based control with hysteresis and safety thresholds |
| Safety interlocks | 10-second maximum runtime and 5-second cooldown |
| Historical analysis | Recharts-based sensor graphs and latest-reading history |
| Command audit trail | Published command status, node, topic, and timestamp |
| Persistent storage | Sensor readings and command history stored in SQLite |
| Wokwi simulation | Virtual ESP32 hardware test environment |

---

## System Architecture

```text
+----------------------+       MQTT (TCP/1883)       +----------------------+
| ESP32 / Wokwi Node   | <--------------------------> | Mosquitto MQTT Broker|
| Soil, DHT22, LDR     | farm/node1/data/status      +----------+-----------+
| Relay / Pump control | farm/node1/command                     |
+----------+-----------+                                         | Paho MQTT
           |                                                     v
           |                                                   +------------------+
           | HTTP REST                                          | FastAPI Backend  |
           +-------------------------------------------------> | SQLite Database  |
                                                               +---------+--------+
                                                                         |
                                                                         | HTTP/JSON
                                                                         v
                                                               +------------------+
                                                               | React Dashboard  |
                                                               | Recharts + Vite  |
                                                               +------------------+
```

---

## Technologies Used

| Area | Technology |
| :--- | :--- |
| Microcontroller | ESP32 |
| Firmware | Arduino C++ |
| Virtual hardware | Wokwi |
| Messaging | Eclipse Mosquitto, MQTT |
| Backend | Python, FastAPI, Paho MQTT |
| Database | SQLite |
| Frontend | React, Vite, Recharts |
| Testing | Pytest |

---

## Hardware Components

| Component | ESP32 GPIO | Function |
| :--- | :---: | :--- |
| Soil moisture sensor or potentiometer | `GPIO34` | Soil moisture analog input |
| DHT22 | `GPIO4` | Temperature and humidity |
| LDR light sensor | `GPIO35` | Ambient light level |
| Relay module signal | `GPIO25` | Pump relay control |
| Pump indicator LED | `GPIO26` | Displays pump state |

---

## Software Requirements

- Windows 10 or 11
- Python 3.10 or newer
- Node.js 18 or newer with npm
- Eclipse Mosquitto for local MQTT testing
- Modern web browser
- Wokwi account for virtual ESP32 simulation
- Git and GitHub

---

## Dashboard Screenshots

### Wokwi Virtual Hardware

![Wokwi project overview](screenshots/wokwi-project-overview.png)

*ESP32 project editor with the complete virtual circuit and firmware.*

![LDR simulation control](screenshots/ldr-simulation-control.png)

*LDR illumination control used to test the light-sensor input.*

![DHT22 simulation control](screenshots/dht22-simulation-control.png)

*DHT22 temperature and humidity controls used during simulation.*

![Wokwi sensor output](screenshots/wokwi-sensor-output.png)

*Serial Monitor output showing live virtual sensor readings.*

### React Monitoring Dashboard

![Dashboard overview](screenshots/dashboard-overview.png)

*Main dashboard with live sensor cards, irrigation status, pump controls, and historical charts.*

![Dashboard live controls](screenshots/dashboard-live-controls.png)

*Pump command feedback and live dashboard status.*

![Dashboard historical charts](screenshots/dashboard-historical-charts.png)

*Historical soil moisture, temperature, and humidity charts.*

### Chart and Command Interaction

| Soil moisture chart | Temperature and humidity chart |
| :---: | :---: |
| ![Soil moisture chart](screenshots/soil-moisture-chart.png) | ![Temperature and humidity chart](screenshots/temperature-humidity-chart.png) |

| Pump control status | Pump command response |
| :---: | :---: |
| ![Pump control status](screenshots/pump-control-status.png) | ![Pump command response](screenshots/pump-command-response.png) |

![Command history](screenshots/command-history.png)

*Command history provides an audit trail of recent irrigation actions.*

---

## Installation and Setup

```powershell
git clone https://github.com/vinodkuwar/IoT-Enabled-Smart-Agriculture-Monitoring-System.git
cd IoT-Enabled-Smart-Agriculture-Monitoring-System
```

Create environment files from the safe templates:

```powershell
copy .env.example .env
copy frontend\.env.example frontend\.env
```

Install backend dependencies:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r backend\requirements.txt
```

Install frontend dependencies:

```powershell
cd frontend
npm install
cd ..
```

For the complete Windows setup, see [docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md).

---

## Backend Configuration

Start the MQTT broker when using local MQTT:

```powershell
scripts\start_mqtt.bat
```

Start the FastAPI backend:

```powershell
scripts\start_backend.bat
```

The backend normally runs at:

- API: `http://127.0.0.1:8000`
- Swagger documentation: `http://127.0.0.1:8000/docs`

The SQLite database is created automatically. Never commit a real `.env`, password, API key, MQTT credential, or private token.

---

## MQTT Communication

The system uses these topics:

| Topic | Purpose |
| :--- | :--- |
| `farm/node1/data` | ESP32 telemetry |
| `farm/node1/status` | Device and pump status |
| `farm/node1/command` | Remote pump commands |
| `farm/node1/availability` | Device availability |

Supported commands:

- `PUMP_ON`
- `PUMP_OFF`
- `AUTO`
- `STOP`
- `RESET`

See [mqtt/topics.md](mqtt/topics.md) for payload formats.

---

## Frontend Execution

```powershell
scripts\start_frontend.bat
```

Or run it manually:

```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173`.

---

## Irrigation Automation and Safety

The firmware and backend are designed with a safety-first irrigation flow:

- Pump starts OFF after reboot.
- Maximum continuous pump runtime is limited to 10 seconds.
- Minimum OFF cooldown is 5 seconds.
- Invalid sensor readings prevent unsafe irrigation.
- Automatic mode uses moisture hysteresis.
- Emergency `STOP` has priority over normal pump commands.
- `RESET` clears the stop state only when the system is safe.
- The firmware continues local safety behavior even if Wi-Fi or MQTT disconnects.

For real physical hardware, calibrate soil thresholds and never power a pump directly from an ESP32 GPIO. Use an appropriately rated relay or MOSFET module and a separate pump power supply.

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Backend health |
| `GET` | `/api/status` | Current pump and device status |
| `GET` | `/api/sensors/latest` | Latest sensor reading |
| `GET` | `/api/sensors/history?limit=50` | Historical readings |
| `POST` | `/api/commands` | Publish an irrigation command |
| `GET` | `/api/commands/history?limit=20` | Recent command audit history |

Example:

```powershell
curl -X POST http://127.0.0.1:8000/api/commands ^
  -H "Content-Type: application/json" ^
  -d "{\"command\":\"PUMP_OFF\",\"node_id\":\"node1\"}"
```

---

## Testing and Verification

Run Python tests:

```powershell
scripts\run_tests.bat
```

Or:

```powershell
python -m pytest tests -v
```

Build the frontend:

```powershell
cd frontend
npm run build
```

Test documentation and recorded results are available in [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

---

## Project Directory Structure

```text
IoT-Enabled-Smart-Agriculture-Monitoring-System/
├── backend/          # FastAPI application and MQTT integration
├── database/         # SQLite helpers and schema
├── docs/             # Setup, phase, and test documentation
├── firmware/         # Firmware-related project assets
├── frontend/         # React and Recharts dashboard
├── mqtt/             # Mosquitto configuration and topic documentation
├── scripts/          # Windows startup and test scripts
├── screenshots/      # Project and dashboard screenshots
├── tests/            # Automated Python tests
├── wokwi/            # ESP32 Wokwi diagram, firmware, and libraries
├── .env.example      # Safe environment template
├── .gitignore        # Secret and dependency exclusions
└── README.md         # Project documentation
```

---

## Future Improvements

- Deploy the backend and dashboard securely
- Add TLS and MQTT authentication
- Add user authentication and role-based controls
- Add real soil and weather sensor calibration
- Integrate weather forecasting
- Add notifications and irrigation schedules
- Add containerized deployment with Docker
- Add automated CI/CD testing
- Integrate a mobile application

---

## Author and GitHub Repository

**Author:** Vinod Kumar  
**Account:** [github.com/vinodkuwar](https://github.com/vinodkuwar)  
**Repository:** [IoT-Enabled-Smart-Agriculture-Monitoring-System](https://github.com/vinodkuwar/IoT-Enabled-Smart-Agriculture-Monitoring-System)
