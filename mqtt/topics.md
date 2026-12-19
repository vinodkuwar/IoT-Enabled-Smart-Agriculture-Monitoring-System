# MQTT Topics Reference — Smart Agriculture Monitoring System

Broker: **Eclipse Mosquitto** (default port `1883`)  
Node ID: `node1`

| Topic | Direction | Retain | Description |
| :--- | :--- | :---: | :--- |
| `farm/node1/data` | ESP32 → Broker | `false` | Periodic JSON sensor telemetry (soil, LDR, DHT22, pump state, mode) |
| `farm/node1/status` | ESP32 → Broker | `true` | Current pump, LED, control mode, emergency stop, and reason JSON |
| `farm/node1/command` | Broker → ESP32 | `false` | Remote control commands (`PUMP_ON`, `PUMP_OFF`, `AUTO`, `STOP`, `RESET`) |
| `farm/node1/availability` | ESP32 → Broker | `true` | `"online"` on connect; `"offline"` via MQTT Last Will (LWT) |

---

## Payload Examples

### 1. `farm/node1/data` (Telemetry)
```json
{
  "node": "node1",
  "soil_raw": 2048,
  "soil_pct": 50,
  "ldr_raw": 1001,
  "temperature": 24.0,
  "humidity": 40.0,
  "sensors_valid": true,
  "pump_on": false,
  "mode": "AUTO",
  "emergency_stop": false,
  "uptime_s": 12
}
```
*(If DHT22 returns `NaN`, `temperature` and `humidity` are serialized as `null` and `sensors_valid` is `false`.)*

### 2. `farm/node1/status` (Pump & Safety State)
```json
{
  "node": "node1",
  "pump": "OFF",
  "led": "OFF",
  "mode": "AUTO",
  "emergency_stop": false,
  "reason": "Hysteresis band (maintaining OFF)",
  "runtime_s": 0,
  "cooldown_remaining_s": 0
}
```

### 3. `farm/node1/command` (Supported Commands)
Plain-text payloads (case-insensitive):
- `PUMP_ON` — Switch to manual ON request (still subject to emergency stop, valid sensors, 5s cooldown, and 10s max runtime)
- `PUMP_OFF` — Switch to manual OFF (immediately turns pump OFF and starts 5s cooldown)
- `AUTO` — Return to automatic hysteresis irrigation mode (cannot override active emergency stop)
- `STOP` — Latch emergency stop ON and immediately cut off pump/LED
- `RESET` — Clear emergency stop, return to `AUTO` mode, and enforce 5s cooldown

### 4. `farm/node1/availability` (LWT)
- Online: `online` (retained)
- Unexpected disconnect / offline: `offline` (retained via Last Will and Testament)
