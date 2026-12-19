#include <WiFi.h>
#include <PubSubClient.h>
#include "DHT.h"

// ============================================================================
// ESP32 Pin Configuration (matches wokwi/diagram.json)
// ============================================================================
#define SOIL_PIN 34   // Soil moisture potentiometer (ADC1_CH6, input-only)
#define DHT_PIN 4     // DHT22 temperature & humidity sensor
#define LDR_PIN 35    // LDR analog output (ADC1_CH7, input-only)
#define RELAY_PIN 25  // Relay module IN pin
#define LED_PIN 26    // Pump indicator LED (ON = pump ON, OFF = pump OFF)

// ============================================================================
// Wi-Fi & MQTT Configuration Placeholders
// Never commit real Wi-Fi passwords or broker credentials.
// ============================================================================
#define WIFI_SSID        "Wokwi-GUEST"
#define WIFI_PASSWORD    ""

// Public HiveMQ broker for Wokwi web simulation (no local gateway required).
// secrets.h may override Wi-Fi credentials and other local-only settings.
#define MQTT_BROKER_HOST "broker.hivemq.com"
#define MQTT_BROKER_PORT 1883
#define MQTT_CLIENT_ID   "smart-agri-esp32-node1"
#define MQTT_USERNAME    ""
#define MQTT_PASSWORD    ""

#define TOPIC_DATA         "farm/node1/data"
#define TOPIC_STATUS       "farm/node1/status"
#define TOPIC_COMMAND      "farm/node1/command"
#define TOPIC_AVAILABILITY "farm/node1/availability"

// Local-only Wi-Fi credentials. secrets.h is git-ignored.
#if __has_include("secrets.h")
  #include "secrets.h"
#endif

// ============================================================================
// Relay Polarity Configuration
// ============================================================================
// Wokwi's wokwi-relay-module defaults to "npn" (active-HIGH: HIGH = ON, LOW = OFF).
// Set RELAY_ACTIVE_HIGH to false if using an active-LOW physical relay module
// or if wokwi-relay-module has "transistor": "pnp" in diagram.json.
#define RELAY_ACTIVE_HIGH true
#define RELAY_ON  (RELAY_ACTIVE_HIGH ? HIGH : LOW)
#define RELAY_OFF (RELAY_ACTIVE_HIGH ? LOW : HIGH)

// ============================================================================
// Moisture Thresholds & Hysteresis (CALIBRATION REQUIRED FOR REAL HARDWARE)
// ============================================================================
#define SOIL_SENSOR_INVERTED false
#define ADC_MIN 0
#define ADC_MAX 4095

#define SOIL_DRY_THRESHOLD_PCT 35
#define SOIL_WET_THRESHOLD_PCT 65

// ============================================================================
// Safety & Connectivity Timings (milliseconds)
// ============================================================================
#define MAX_PUMP_RUNTIME_MS     10000UL  // Maximum continuous pump run: 10 seconds
#define MIN_PUMP_OFF_TIME_MS    5000UL   // Minimum cooldown after pump OFF: 5 seconds
#define SENSOR_INTERVAL_MS      2000UL   // Sensor read & telemetry interval: 2 seconds
#define WIFI_RETRY_INTERVAL_MS  10000UL  // Non-blocking Wi-Fi reconnect interval
#define MQTT_RETRY_INTERVAL_MS  5000UL   // Non-blocking MQTT reconnect interval

// Initial real-hardware sensor testing: force pump/relay/LED OFF.
// Set to 0 only for the later approved pump-validation stage.
#define PUMP_DISABLED_FOR_INITIAL_TEST 1
#define INITIAL_TEST_OFF_REASON "Initial test safe mode: pump disabled"

// ============================================================================
// Control Modes & Global State
// ============================================================================
enum ControlMode {
  MODE_AUTO = 0,
  MODE_MANUAL_ON = 1,
  MODE_MANUAL_OFF = 2
};

#define DHT_TYPE DHT22
DHT dht(DHT_PIN, DHT_TYPE);

WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);

ControlMode controlMode = MODE_AUTO;
bool pumpOn = false;
bool emergencyStop = false;
bool hasPumpRunOnce = false;
bool statusPublishPending = false;

unsigned long pumpStartTimeMs = 0;
unsigned long lastPumpOffTimeMs = 0;
unsigned long lastSensorSampleMs = 0;
unsigned long lastWifiAttemptMs = 0;
unsigned long lastMqttAttemptMs = 0;

int lastSoilRaw = 0;
int lastSoilPct = 0;
int lastLightRaw = 0;
float lastTempC = NAN;
float lastHumidityPct = NAN;
bool sensorsValid = false;
const char* pumpReason = "Startup (OFF)";

String serialCmdBuffer = "";

const char* modeToString(ControlMode mode) {
  switch (mode) {
    case MODE_MANUAL_ON:  return "MANUAL_ON";
    case MODE_MANUAL_OFF: return "MANUAL_OFF";
    case MODE_AUTO:
    default:              return "AUTO";
  }
}

int convertSoilRawToMoisturePct(int rawValue) {
  int clamped = constrain(rawValue, ADC_MIN, ADC_MAX);
  if (SOIL_SENSOR_INVERTED) {
    return map(clamped, ADC_MIN, ADC_MAX, 100, 0);
  }
  return map(clamped, ADC_MIN, ADC_MAX, 0, 100);
}

void applyOutputs(bool turnOn) {
#if PUMP_DISABLED_FOR_INITIAL_TEST
  // Defense in depth: no caller can energize the relay or indicator LED.
  turnOn = false;
#endif
  digitalWrite(RELAY_PIN, turnOn ? RELAY_ON : RELAY_OFF);
  digitalWrite(LED_PIN, turnOn ? HIGH : LOW);
}

unsigned long getCooldownRemainingSec(unsigned long nowMs) {
  if (!pumpOn && hasPumpRunOnce && (nowMs - lastPumpOffTimeMs) < MIN_PUMP_OFF_TIME_MS) {
    return (MIN_PUMP_OFF_TIME_MS - (nowMs - lastPumpOffTimeMs) + 999UL) / 1000UL;
  }
  return 0;
}

unsigned long getPumpRuntimeSec(unsigned long nowMs) {
  if (pumpOn) {
    return (nowMs - pumpStartTimeMs) / 1000UL;
  }
  return 0;
}

void publishStatus(unsigned long nowMs) {
  if (!mqttClient.connected()) {
    return;
  }
  char payload[256];
  snprintf(
    payload,
    sizeof(payload),
    "{\"node\":\"node1\",\"pump\":\"%s\",\"led\":\"%s\",\"mode\":\"%s\",\"emergency_stop\":%s,\"reason\":\"%s\",\"runtime_s\":%lu,\"cooldown_remaining_s\":%lu}",
    pumpOn ? "ON" : "OFF",
    pumpOn ? "ON" : "OFF",
    modeToString(controlMode),
    emergencyStop ? "true" : "false",
    pumpReason,
    getPumpRuntimeSec(nowMs),
    getCooldownRemainingSec(nowMs)
  );
  mqttClient.publish(TOPIC_STATUS, payload, true);
  statusPublishPending = false;
}

void publishTelemetry(unsigned long nowMs) {
  if (!mqttClient.connected()) {
    return;
  }
  char tempBuf[16];
  char humBuf[16];
  if (isnan(lastTempC)) {
    snprintf(tempBuf, sizeof(tempBuf), "null");
  } else {
    snprintf(tempBuf, sizeof(tempBuf), "%.1f", lastTempC);
  }
  if (isnan(lastHumidityPct)) {
    snprintf(humBuf, sizeof(humBuf), "null");
  } else {
    snprintf(humBuf, sizeof(humBuf), "%.1f", lastHumidityPct);
  }

  char payload[320];
  snprintf(
    payload,
    sizeof(payload),
    "{\"node\":\"node1\",\"soil_raw\":%d,\"soil_pct\":%d,\"ldr_raw\":%d,\"temperature\":%s,\"humidity\":%s,\"sensors_valid\":%s,\"pump_on\":%s,\"mode\":\"%s\",\"emergency_stop\":%s,\"uptime_s\":%lu}",
    lastSoilRaw,
    lastSoilPct,
    lastLightRaw,
    tempBuf,
    humBuf,
    sensorsValid ? "true" : "false",
    pumpOn ? "true" : "false",
    modeToString(controlMode),
    emergencyStop ? "true" : "false",
    nowMs / 1000UL
  );
  mqttClient.publish(TOPIC_DATA, payload, false);
}

void setPumpState(bool turnOn, const char* reason, unsigned long nowMs) {
#if PUMP_DISABLED_FOR_INITIAL_TEST
  // Block every ON request before it can change state, start runtime timing,
  // or call applyOutputs(true).
  if (turnOn) {
    pumpOn = false;
    pumpReason = INITIAL_TEST_OFF_REASON;
    applyOutputs(false);
    statusPublishPending = true;
    Serial.println("[SAFETY] PUMP_ON blocked: initial test safe mode");
    return;
  }
#endif

  if (turnOn && !pumpOn) {
    pumpOn = true;
    hasPumpRunOnce = true;
    pumpStartTimeMs = nowMs;
    pumpReason = reason;
    applyOutputs(true);
    statusPublishPending = true;
    Serial.print("[EVENT] Pump turned ON: ");
    Serial.println(reason);
  } else if (!turnOn && pumpOn) {
    pumpOn = false;
    lastPumpOffTimeMs = nowMs;
    pumpReason = reason;
    applyOutputs(false);
    statusPublishPending = true;
    Serial.print("[EVENT] Pump turned OFF: ");
    Serial.println(reason);
  } else {
    pumpReason = reason;
    applyOutputs(pumpOn);
  }
}

void triggerEmergencyStop(const char* reason, unsigned long nowMs) {
  emergencyStop = true;
  statusPublishPending = true;
  if (pumpOn) {
    setPumpState(false, reason, nowMs);
  } else {
    pumpReason = reason;
    applyOutputs(false);
    Serial.print("[SAFETY] Emergency Stop active: ");
    Serial.println(reason);
  }
}

void clearEmergencyStop(unsigned long nowMs) {
  emergencyStop = false;
  controlMode = MODE_AUTO;
  hasPumpRunOnce = true;
  lastPumpOffTimeMs = nowMs;
  pumpReason = "Emergency Stop cleared (cooldown)";
  statusPublishPending = true;
  Serial.println("[SAFETY] Emergency Stop cleared. Mode=AUTO, Cooldown active (5s).");
}

void processCommand(String cmd, const char* source, unsigned long nowMs) {
  cmd.trim();
  cmd.toUpperCase();
  if (cmd.length() == 0) {
    return;
  }

  Serial.print("[CMD:");
  Serial.print(source);
  Serial.print("] ");
  Serial.println(cmd);

  if (cmd == "STOP" || cmd == "ESTOP" || cmd == "E") {
    triggerEmergencyStop("EMERGENCY STOP command", nowMs);
  } else if (cmd == "RESET" || cmd == "CLEAR") {
    if (emergencyStop) {
      clearEmergencyStop(nowMs);
    } else {
      Serial.println("[INFO] Emergency Stop is not active.");
    }
  } else if (cmd == "PUMP_ON") {
    if (emergencyStop) {
      Serial.println("[SAFETY] PUMP_ON rejected: Emergency Stop is active.");
      statusPublishPending = true;
    } else {
#if PUMP_DISABLED_FOR_INITIAL_TEST
      Serial.println("[SAFETY] PUMP_ON rejected: initial test safe mode.");
      pumpReason = INITIAL_TEST_OFF_REASON;
      statusPublishPending = true;
#else
      controlMode = MODE_MANUAL_ON;
      statusPublishPending = true;
#endif
    }
  } else if (cmd == "PUMP_OFF") {
    controlMode = MODE_MANUAL_OFF;
    setPumpState(false, "Manual PUMP_OFF command", nowMs);
    statusPublishPending = true;
  } else if (cmd == "AUTO") {
    controlMode = MODE_AUTO;
    statusPublishPending = true;
    if (emergencyStop) {
      Serial.println("[SAFETY] Mode set to AUTO, but Emergency Stop remains active until RESET.");
    }
  } else {
    Serial.print("[INFO] Unknown command: ");
    Serial.print(cmd);
    Serial.println(" (Valid: PUMP_ON, PUMP_OFF, AUTO, STOP, RESET)");
  }
}

void mqttCallback(char* topic, byte* payload, unsigned int length) {
  String msg = "";
  for (unsigned int i = 0; i < length && i < 64; i++) {
    msg += (char)payload[i];
  }
  if (strcmp(topic, TOPIC_COMMAND) == 0) {
    processCommand(msg, "MQTT", millis());
  }
}

void handleSerialCommands(unsigned long nowMs) {
  while (Serial.available() > 0) {
    char ch = (char)Serial.read();
    if (ch == '\n' || ch == '\r') {
      processCommand(serialCmdBuffer, "SERIAL", nowMs);
      serialCmdBuffer = "";
    } else if (serialCmdBuffer.length() < 32) {
      serialCmdBuffer += ch;
    }
  }
}

void maintainConnectivity(unsigned long nowMs) {
  if (WiFi.status() != WL_CONNECTED) {
    if ((nowMs - lastWifiAttemptMs) >= WIFI_RETRY_INTERVAL_MS) {
      lastWifiAttemptMs = nowMs;
      Serial.println("[NET] Reconnecting Wi-Fi...");
      WiFi.reconnect();
    }
    return;
  }

  if (!mqttClient.connected()) {
    if ((nowMs - lastMqttAttemptMs) >= MQTT_RETRY_INTERVAL_MS) {
      lastMqttAttemptMs = nowMs;
      Serial.print("[MQTT] Connecting to ");
      Serial.print(MQTT_BROKER_HOST);
      Serial.print(":");
      Serial.println(MQTT_BROKER_PORT);

      bool connected = false;
      if (strlen(MQTT_USERNAME) > 0) {
        connected = mqttClient.connect(
          MQTT_CLIENT_ID,
          MQTT_USERNAME,
          MQTT_PASSWORD,
          TOPIC_AVAILABILITY,
          0,
          true,
          "offline"
        );
      } else {
        connected = mqttClient.connect(
          MQTT_CLIENT_ID,
          TOPIC_AVAILABILITY,
          0,
          true,
          "offline"
        );
      }

      if (connected) {
        Serial.println("[MQTT] Connected.");
        mqttClient.publish(TOPIC_AVAILABILITY, "online", true);
        mqttClient.subscribe(TOPIC_COMMAND);
        publishStatus(nowMs);
      } else {
        Serial.print("[MQTT] Connect failed, rc=");
        Serial.println(mqttClient.state());
      }
    }
  } else {
    mqttClient.loop();
  }
}

void sampleSensors() {
  lastSoilRaw = analogRead(SOIL_PIN);
  lastLightRaw = analogRead(LDR_PIN);
  lastTempC = dht.readTemperature();
  lastHumidityPct = dht.readHumidity();

  bool soilOk = (lastSoilRaw >= ADC_MIN && lastSoilRaw <= ADC_MAX);
  bool ldrOk = (lastLightRaw >= ADC_MIN && lastLightRaw <= ADC_MAX);
  bool dhtOk = (!isnan(lastTempC) && !isnan(lastHumidityPct));

  sensorsValid = (soilOk && ldrOk && dhtOk);
  if (soilOk) {
    lastSoilPct = convertSoilRawToMoisturePct(lastSoilRaw);
  }
}

void evaluateIrrigationControl(unsigned long nowMs) {
  // 1. Emergency stop always takes highest priority
  if (emergencyStop) {
    setPumpState(false, "EMERGENCY STOP active", nowMs);
    return;
  }

  // 2. Sensor validity safety check
  if (!sensorsValid) {
    setPumpState(false, "Safety OFF: Invalid sensor reading", nowMs);
    return;
  }

#if PUMP_DISABLED_FOR_INITIAL_TEST
  // 3. Initial hardware sensor-test lockout. Emergency Stop and invalid-sensor
  //    safety checks above keep their higher priority.
  setPumpState(false, INITIAL_TEST_OFF_REASON, nowMs);
  return;
#endif

  // 4. Enforce maximum continuous runtime (10 seconds) for BOTH AUTO and MANUAL_ON
  if (pumpOn && (nowMs - pumpStartTimeMs) >= MAX_PUMP_RUNTIME_MS) {
    if (controlMode == MODE_MANUAL_ON) {
      controlMode = MODE_MANUAL_OFF;
    }
    setPumpState(false, "Safety OFF: Max runtime (10s) reached", nowMs);
    return;
  }

  // 5. Manual OFF mode
  if (controlMode == MODE_MANUAL_OFF) {
    setPumpState(false, "Manual OFF", nowMs);
    return;
  }

  // 6. Manual ON mode (still obeys 5s cooldown and 10s max runtime)
  if (controlMode == MODE_MANUAL_ON) {
    if (!pumpOn) {
      if (hasPumpRunOnce && (nowMs - lastPumpOffTimeMs) < MIN_PUMP_OFF_TIME_MS) {
        pumpReason = "Manual ON waiting (min 5s cooldown)";
        return;
      }
      setPumpState(true, "Manual PUMP_ON (safety active)", nowMs);
    } else {
      pumpReason = "Manual ON (safety active)";
    }
    return;
  }

  // 7. Automatic hysteresis mode (MODE_AUTO)
  if (pumpOn) {
    if (lastSoilPct >= SOIL_WET_THRESHOLD_PCT) {
      setPumpState(false, "Soil reached wet threshold", nowMs);
      return;
    }
    pumpReason = "Irrigating (soil below wet threshold)";
    return;
  }

  if (lastSoilPct <= SOIL_DRY_THRESHOLD_PCT) {
    if (hasPumpRunOnce && (nowMs - lastPumpOffTimeMs) < MIN_PUMP_OFF_TIME_MS) {
      pumpReason = "Cooldown active (min 5s OFF)";
      return;
    }
    setPumpState(true, "Soil is dry (below dry threshold)", nowMs);
  } else if (lastSoilPct >= SOIL_WET_THRESHOLD_PCT) {
    pumpReason = "Soil is wet";
  } else {
    pumpReason = "Hysteresis band (maintaining OFF)";
  }
}

void printStatusReport(unsigned long nowMs) {
  Serial.println("----------------------------------------");
  Serial.print("Soil Moisture Raw (GPIO34): ");
  Serial.print(lastSoilRaw);
  Serial.print(" | Estimated Moisture: ");
  Serial.print(lastSoilPct);
  Serial.println(" %");

  Serial.print("Light Level (GPIO35): ");
  Serial.println(lastLightRaw);

  if (isnan(lastTempC) || isnan(lastHumidityPct)) {
    Serial.println("DHT22 reading failed! (Invalid sensor data)");
  } else {
    Serial.print("Temperature: ");
    Serial.print(lastTempC);
    Serial.println(" C");

    Serial.print("Humidity: ");
    Serial.print(lastHumidityPct);
    Serial.println(" %");
  }

  Serial.print("Mode: ");
  Serial.print(modeToString(controlMode));
  Serial.print(" | Pump/Relay: ");
  Serial.print(pumpOn ? "ON" : "OFF");
  Serial.print(" | LED (GPIO26): ");
  Serial.print(pumpOn ? "ON" : "OFF");
  Serial.print(" | WiFi: ");
  Serial.print(WiFi.status() == WL_CONNECTED ? "OK" : "OFFLINE");
  Serial.print(" | MQTT: ");
  Serial.println(mqttClient.connected() ? "OK" : "OFFLINE");

  Serial.print("Reason: ");
  Serial.println(pumpReason);

  if (pumpOn) {
    Serial.print("Pump Runtime: ");
    Serial.print(getPumpRuntimeSec(nowMs));
    Serial.print(" / ");
    Serial.print(MAX_PUMP_RUNTIME_MS / 1000UL);
    Serial.println(" s");
  } else if (getCooldownRemainingSec(nowMs) > 0) {
    Serial.print("Cooldown Remaining: ");
    Serial.print(getCooldownRemainingSec(nowMs));
    Serial.println(" s");
  }
}

void setup() {
  Serial.begin(115200);

  // Safe startup: drive relay and indicator LED OFF immediately
  digitalWrite(RELAY_PIN, RELAY_OFF);
  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, RELAY_OFF);

  digitalWrite(LED_PIN, LOW);
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);

  analogReadResolution(12);
  dht.begin();

  // Start Wi-Fi & configure MQTT without blocking safety startup
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  lastWifiAttemptMs = millis();

  mqttClient.setServer(MQTT_BROKER_HOST, MQTT_BROKER_PORT);
  mqttClient.setCallback(mqttCallback);
  mqttClient.setBufferSize(512);
  mqttClient.setSocketTimeout(2);

  Serial.println();
  Serial.println("Smart Agriculture Monitoring & Irrigation System (Phase 4: MQTT) Started!");
  Serial.println("Relay is OFF at startup. Commands: PUMP_ON, PUMP_OFF, AUTO, STOP, RESET");
#if PUMP_DISABLED_FOR_INITIAL_TEST
  Serial.println("[SAFETY] Initial test safe mode enabled: pump output disabled.");
#endif
  Serial.print("Thresholds (Calibration Required): Dry <= ");
  Serial.print(SOIL_DRY_THRESHOLD_PCT);
  Serial.print("% | Wet >= ");
  Serial.print(SOIL_WET_THRESHOLD_PCT);
  Serial.println("%");

  unsigned long nowMs = millis();
  sampleSensors();
  printStatusReport(nowMs);
  lastSensorSampleMs = nowMs;
}

void loop() {
  unsigned long nowMs = millis();

  handleSerialCommands(nowMs);

  // Safety runtime cutoff runs before and after network handling
  if (pumpOn && (nowMs - pumpStartTimeMs) >= MAX_PUMP_RUNTIME_MS) {
    evaluateIrrigationControl(nowMs);
  }

  maintainConnectivity(nowMs);

  nowMs = millis();
  if (pumpOn && (nowMs - pumpStartTimeMs) >= MAX_PUMP_RUNTIME_MS) {
    evaluateIrrigationControl(nowMs);
  }

  if (statusPublishPending) {
    publishStatus(nowMs);
  }

  if ((nowMs - lastSensorSampleMs) >= SENSOR_INTERVAL_MS) {
    lastSensorSampleMs = nowMs;
    sampleSensors();
    evaluateIrrigationControl(nowMs);
    printStatusReport(nowMs);
    publishTelemetry(nowMs);
    publishStatus(nowMs);
  }

  delay(50);
}
