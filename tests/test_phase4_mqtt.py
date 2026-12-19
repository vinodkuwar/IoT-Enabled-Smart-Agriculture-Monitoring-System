"""Automated structural, payload, and safety-logic tests for Phase 4 MQTT integration."""

import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SKETCH_PATH = ROOT / "wokwi" / "sketch" / "sketch.ino"
LIBRARIES_PATH = ROOT / "wokwi" / "libraries.txt"
MOSQUITTO_CONF = ROOT / "mqtt" / "mosquitto.conf"
TOPICS_MD = ROOT / "mqtt" / "topics.md"
ENV_EXAMPLE = ROOT / ".env.example"

EXPECTED_TOPICS = (
    "farm/node1/data",
    "farm/node1/status",
    "farm/node1/command",
    "farm/node1/availability",
)


class MqttIrrigationModel:
    """Python mirror of Phase 4 evaluateIrrigationControl + processCommand."""

    DRY_PCT = 35
    WET_PCT = 65
    MAX_RUNTIME_MS = 10_000
    MIN_OFF_MS = 5_000

    def __init__(self):
        self.mode = "AUTO"
        self.pump_on = False
        self.emergency_stop = False
        self.has_run_once = False
        self.pump_start_ms = 0
        self.last_off_ms = 0
        self.reason = "Startup (OFF)"

    def command(self, cmd: str, now_ms: int):
        cmd = cmd.strip().upper()
        if cmd in ("STOP", "ESTOP", "E"):
            self.emergency_stop = True
            if self.pump_on:
                self.pump_on = False
                self.last_off_ms = now_ms
            self.reason = "EMERGENCY STOP command"
        elif cmd in ("RESET", "CLEAR"):
            if self.emergency_stop:
                self.emergency_stop = False
                self.mode = "AUTO"
                self.has_run_once = True
                self.last_off_ms = now_ms
                self.reason = "Emergency Stop cleared (cooldown)"
        elif cmd == "PUMP_ON":
            if not self.emergency_stop:
                self.mode = "MANUAL_ON"
        elif cmd == "PUMP_OFF":
            self.mode = "MANUAL_OFF"
            if self.pump_on:
                self.pump_on = False
                self.last_off_ms = now_ms
            self.reason = "Manual PUMP_OFF command"
        elif cmd == "AUTO":
            self.mode = "AUTO"

    def step(self, now_ms: int, soil_pct: int, sensors_valid: bool) -> bool:
        if self.emergency_stop:
            if self.pump_on:
                self.pump_on = False
                self.last_off_ms = now_ms
            self.reason = "EMERGENCY STOP active"
            return self.pump_on

        if not sensors_valid:
            if self.pump_on:
                self.pump_on = False
                self.last_off_ms = now_ms
            self.reason = "Safety OFF: Invalid sensor reading"
            return self.pump_on

        if self.pump_on and (now_ms - self.pump_start_ms) >= self.MAX_RUNTIME_MS:
            if self.mode == "MANUAL_ON":
                self.mode = "MANUAL_OFF"
            self.pump_on = False
            self.last_off_ms = now_ms
            self.reason = "Safety OFF: Max runtime (10s) reached"
            return self.pump_on

        if self.mode == "MANUAL_OFF":
            if self.pump_on:
                self.pump_on = False
                self.last_off_ms = now_ms
            self.reason = "Manual OFF"
            return self.pump_on

        if self.mode == "MANUAL_ON":
            if not self.pump_on:
                if self.has_run_once and (now_ms - self.last_off_ms) < self.MIN_OFF_MS:
                    self.reason = "Manual ON waiting (min 5s cooldown)"
                    return self.pump_on
                self.pump_on = True
                self.has_run_once = True
                self.pump_start_ms = now_ms
                self.reason = "Manual PUMP_ON (safety active)"
            return self.pump_on

        # MODE_AUTO
        if self.pump_on:
            if soil_pct >= self.WET_PCT:
                self.pump_on = False
                self.last_off_ms = now_ms
                self.reason = "Soil reached wet threshold"
            return self.pump_on

        if soil_pct <= self.DRY_PCT:
            if self.has_run_once and (now_ms - self.last_off_ms) < self.MIN_OFF_MS:
                self.reason = "Cooldown active (min 5s OFF)"
                return self.pump_on
            self.pump_on = True
            self.has_run_once = True
            self.pump_start_ms = now_ms
            self.reason = "Soil is dry (below dry threshold)"
        return self.pump_on


class TestPhase4Files(unittest.TestCase):
    def test_mqtt_files_exist(self):
        for p in (SKETCH_PATH, LIBRARIES_PATH, MOSQUITTO_CONF, TOPICS_MD, ENV_EXAMPLE):
            self.assertTrue(p.is_file(), f"Missing file: {p}")

    def test_libraries_include_pubsubclient_and_dht(self):
        libs = LIBRARIES_PATH.read_text(encoding="utf-8")
        self.assertIn("PubSubClient", libs)
        self.assertIn("DHT sensor library", libs)

    def test_topics_present_across_files(self):
        sketch = SKETCH_PATH.read_text(encoding="utf-8")
        topics_doc = TOPICS_MD.read_text(encoding="utf-8")
        env_text = ENV_EXAMPLE.read_text(encoding="utf-8")
        for topic in EXPECTED_TOPICS:
            self.assertIn(topic, sketch)
            self.assertIn(topic, topics_doc)
            self.assertIn(topic, env_text)

    def test_commands_and_safety_preserved_in_sketch(self):
        sketch = SKETCH_PATH.read_text(encoding="utf-8")
        for token in (
            "PUMP_ON",
            "PUMP_OFF",
            "AUTO",
            "STOP",
            "RESET",
            "PubSubClient.h",
            "WiFi.h",
            "setBufferSize(512)",
            "MAX_PUMP_RUNTIME_MS",
            "MIN_PUMP_OFF_TIME_MS",
        ):
            self.assertIn(token, sketch)

        # Ensure placeholder credentials only
        self.assertIn('#define WIFI_SSID        "Wokwi-GUEST"', sketch)
        self.assertIn('#define WIFI_PASSWORD    ""', sketch)
        self.assertIn('#define MQTT_PASSWORD    ""', sketch)

        # Balanced braces/parentheses check
        stripped = re.sub(r"//.*", "", sketch)
        stripped = re.sub(r"/\*.*?\*/", "", stripped, flags=re.DOTALL)
        stripped = re.sub(r'"(?:\\.|[^"\\])*"', '""', stripped)
        stripped = re.sub(r"'(?:\\.|[^'\\])'", "''", stripped)
        self.assertEqual(stripped.count("{"), stripped.count("}"))
        self.assertEqual(stripped.count("("), stripped.count(")"))

    def test_mosquitto_conf_has_listener_1883(self):
        conf = MOSQUITTO_CONF.read_text(encoding="utf-8")
        self.assertIn("listener 1883", conf)
        self.assertIn("allow_anonymous true", conf)

    def test_json_payload_schemas_valid(self):
        # Validate both normal and NaN->null telemetry JSON payloads
        for temp_val, hum_val, valid_str in (("24.0", "40.0", "true"), ("null", "null", "false")):
            telemetry_json = (
                f'{{"node":"node1","soil_raw":2048,"soil_pct":50,"ldr_raw":1001,'
                f'"temperature":{temp_val},"humidity":{hum_val},"sensors_valid":{valid_str},'
                f'"pump_on":false,"mode":"AUTO","emergency_stop":false,"uptime_s":15}}'
            )
            parsed = json.loads(telemetry_json)
            self.assertEqual(parsed["node"], "node1")
            self.assertIn("soil_pct", parsed)

        status_json = (
            '{"node":"node1","pump":"OFF","led":"OFF","mode":"AUTO",'
            '"emergency_stop":false,"reason":"Startup (OFF)","runtime_s":0,"cooldown_remaining_s":0}'
        )
        parsed_status = json.loads(status_json)
        self.assertEqual(parsed_status["pump"], "OFF")


class TestPhase4CommandSafety(unittest.TestCase):
    def test_remote_pump_on_respects_max_runtime_and_cooldown(self):
        ctrl = MqttIrrigationModel()
        ctrl.command("PUMP_ON", 2000)
        self.assertTrue(ctrl.step(2000, 60, True))
        # Exceeds 10s runtime -> forced OFF and reverts to MANUAL_OFF
        self.assertFalse(ctrl.step(12000, 60, True))
        self.assertEqual(ctrl.mode, "MANUAL_OFF")

        # Immediate PUMP_ON during 5s cooldown must wait until cooldown finishes
        ctrl.command("PUMP_ON", 13000)
        self.assertFalse(ctrl.step(14000, 60, True))
        self.assertTrue(ctrl.step(17000, 60, True))

    def test_emergency_stop_overrides_remote_pump_on_and_auto(self):
        ctrl = MqttIrrigationModel()
        ctrl.command("PUMP_ON", 2000)
        self.assertTrue(ctrl.step(2000, 20, True))

        ctrl.command("STOP", 4000)
        self.assertFalse(ctrl.pump_on)

        # PUMP_ON and AUTO cannot bypass active STOP
        ctrl.command("PUMP_ON", 5000)
        self.assertFalse(ctrl.step(10000, 10, True))
        ctrl.command("AUTO", 11000)
        self.assertFalse(ctrl.step(12000, 10, True))

        # RESET clears stop and enforces 5s cooldown before resuming AUTO
        ctrl.command("RESET", 13000)
        self.assertFalse(ctrl.step(15000, 10, True))
        self.assertTrue(ctrl.step(18000, 10, True))

    def test_manual_pump_on_blocked_by_invalid_sensors(self):
        ctrl = MqttIrrigationModel()
        ctrl.command("PUMP_ON", 2000)
        self.assertFalse(ctrl.step(2000, 20, False))


if __name__ == "__main__":
    unittest.main(verbosity=2)
