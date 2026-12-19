# Phase 4 — MQTT Telemetry and Remote Control

**Project:** IoT-Enabled Smart Agriculture Monitoring and Controlling System  
**Firmware:** [sketch.ino](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/wokwi/sketch/sketch.ino)  
**Broker Config:** [mosquitto.conf](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/mqtt/mosquitto.conf)  
**Topics Spec:** [topics.md](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/mqtt/topics.md)

---

## 1. Architecture Overview

The ESP32 connects to Wi-Fi (`Wokwi-GUEST` in Wokwi simulation) and an Eclipse Mosquitto (or compatible MQTT 3.1.1) broker without blocking local irrigation safety logic:
- If Wi-Fi or MQTT is offline or disconnects, automatic hysteresis irrigation, the 10-second max runtime cutoff, 5-second cooldown, invalid-sensor cutoff, and Serial `STOP`/`RESET` commands continue running uninterrupted.
- Real credentials are never committed; configure placeholders in [sketch.ino](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/wokwi/sketch/sketch.ino) and [.env.example](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/.env.example).

---

## 2. Installing and Starting Mosquitto Locally (Windows)

1. **Install Eclipse Mosquitto:**
   - Download from [mosquitto.org/download](https://mosquitto.org/download/) (or install via `winget install EclipseFoundation.Mosquitto`), then ensure Mosquitto's install folder (e.g., `C:\Program Files\mosquitto`) is in your `PATH`.
2. **Start the local broker using the project config:**
   ```powershell
   mosquitto -c "mqtt\mosquitto.conf" -v
   ```
   This starts Mosquitto on port `1883` with anonymous local access enabled for development (`allow_anonymous true`).

---

## 3. MQTT Topics & Payloads

| Topic | Purpose | Retain |
| :--- | :--- | :---: |
| `farm/node1/data` | JSON telemetry (`soil_raw`, `soil_pct`, `ldr_raw`, `temperature`, `humidity`, `sensors_valid`, `pump_on`, `mode`, `emergency_stop`, `uptime_s`) | `false` |
| `farm/node1/status` | Retained JSON status (`pump`, `led`, `mode`, `emergency_stop`, `reason`, `runtime_s`, `cooldown_remaining_s`) | `true` |
| `farm/node1/command` | Incoming control commands: `PUMP_ON`, `PUMP_OFF`, `AUTO`, `STOP`, `RESET` | `false` |
| `farm/node1/availability` | `"online"` on connect; `"offline"` via MQTT Last Will & Testament (LWT) | `true` |

See [topics.md](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/mqtt/topics.md) for full JSON payload examples.

### Remote Command Safety Rules
- **`STOP`:** Highest priority. Immediately turns pump and LED OFF and locks irrigation until `RESET`.
- **`RESET`:** Clears emergency stop, returns mode to `AUTO`, and enforces the 5-second cooldown.
- **`PUMP_ON`:** Rejected if `emergencyStop` is active; otherwise still obeys invalid-sensor cutoff, 5-second cooldown, and 10-second maximum continuous runtime.
- **`PUMP_OFF`:** Turns pump OFF immediately and starts the 5-second cooldown.
- **`AUTO`:** Restores automatic hysteresis irrigation (does not clear an active `STOP`).

---

## 4. Testing in Wokwi

> **Important Note on Localhost vs. Wokwi Browser Simulation:**  
> Wokwi runs in the cloud/browser and **cannot connect directly to `localhost` (`127.0.0.1`)** without the Wokwi Private Gateway. For quick testing in Wokwi's web simulator, [sketch.ino](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/wokwi/sketch/sketch.ino) defaults to `broker.hivemq.com:1883`. When running your backend locally in later phases with Mosquitto, use your local broker host/gateway.

1. Copy [libraries.txt](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/wokwi/libraries.txt) (ensure `PubSubClient` and `DHT sensor library` are present) and [sketch.ino](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/wokwi/sketch/sketch.ino) into your Chrome Wokwi project.
2. Confirm [diagram.json](file:///d:/Ai%20projects/IoT-Enabled%20Smart%20Agriculture%20Monitoring%20System/wokwi/diagram.json) matches your Wokwi `diagram.json` tab.
3. Click **Start the Simulation** and open the **Serial Monitor** (`115200` baud).
4. Confirm `[MQTT] Connected.` appears and `WiFi: OK | MQTT: OK` is printed every 2 seconds.
5. Using an MQTT client (e.g., MQTTX or `mosquitto_sub`/`mosquitto_pub` pointed at the same broker):
   - Subscribe to `farm/node1/#` and verify `"online"` on `farm/node1/availability`, JSON telemetry on `farm/node1/data`, and JSON state on `farm/node1/status`.
   - Publish `PUMP_ON` to `farm/node1/command` → pump & LED turn ON, then cut OFF automatically after 10 seconds (`Max runtime (10s) reached`).
   - Publish `STOP` → pump & LED lock OFF immediately (`EMERGENCY STOP`), and `PUMP_ON` is rejected until `RESET` is published.
   - Publish `AUTO` → returns to automatic potentiometer-driven hysteresis control.
