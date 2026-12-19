"""Automated verification & state-machine tests for Phase 3 Automatic Irrigation."""

import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
WOKWI_DIR = ROOT / "wokwi"
DIAGRAM_PATH = WOKWI_DIR / "diagram.json"
SKETCH_PATH = WOKWI_DIR / "sketch" / "sketch.ino"
LIBRARIES_PATH = WOKWI_DIR / "libraries.txt"
POT_TEST_PATH = WOKWI_DIR / "pot_test.ino"


class IrrigationControllerModel:
    """Python mirror of evaluateIrrigationControl() in wokwi/sketch/sketch.ino."""

    DRY_PCT = 35
    WET_PCT = 65
    MAX_RUNTIME_MS = 10_000
    MIN_OFF_MS = 5_000

    def __init__(self):
        self.pump_on = False
        self.emergency_stop = False
        self.has_run_once = False
        self.pump_start_ms = 0
        self.last_off_ms = 0
        self.reason = "Startup (OFF)"

    def trigger_estop(self, now_ms: int):
        self.emergency_stop = True
        if self.pump_on:
            self.pump_on = False
            self.last_off_ms = now_ms
        self.reason = "EMERGENCY STOP active"

    def clear_estop(self, now_ms: int):
        self.emergency_stop = False
        self.has_run_once = True
        self.last_off_ms = now_ms
        self.reason = "Emergency Stop cleared (cooldown)"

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

        if self.pump_on:
            if (now_ms - self.pump_start_ms) >= self.MAX_RUNTIME_MS:
                self.pump_on = False
                self.last_off_ms = now_ms
                self.reason = "Safety OFF: Max runtime (10s) reached"
                return self.pump_on
            if soil_pct >= self.WET_PCT:
                self.pump_on = False
                self.last_off_ms = now_ms
                self.reason = "Soil reached wet threshold"
                return self.pump_on
            self.reason = "Irrigating (soil below wet threshold)"
            return self.pump_on

        if soil_pct <= self.DRY_PCT:
            if self.has_run_once and (now_ms - self.last_off_ms) < self.MIN_OFF_MS:
                self.reason = "Cooldown active (min 5s OFF)"
                return self.pump_on
            self.pump_on = True
            self.has_run_once = True
            self.pump_start_ms = now_ms
            self.reason = "Soil is dry (below dry threshold)"
        elif soil_pct >= self.WET_PCT:
            self.reason = "Soil is wet"
        else:
            self.reason = "Hysteresis band (maintaining OFF)"

        return self.pump_on


class TestPhase3Files(unittest.TestCase):
    def test_required_files_exist(self):
        for path in (DIAGRAM_PATH, SKETCH_PATH, LIBRARIES_PATH, POT_TEST_PATH):
            self.assertTrue(path.is_file(), f"Missing expected file: {path}")

    def test_diagram_json_pins_and_relay_polarity(self):
        data = json.loads(DIAGRAM_PATH.read_text(encoding="utf-8"))
        parts = {p["id"]: p for p in data["parts"]}
        self.assertEqual(parts["pot1"]["attrs"].get("value"), "512")
        # Default wokwi-relay-module (no transistor="pnp") is active-HIGH (npn)
        self.assertNotEqual(parts["relay1"]["attrs"].get("transistor"), "pnp")

        edges = {(c[0], c[1]) for c in data["connections"]}
        self.assertIn(("pot1:SIG", "esp:34"), edges)
        self.assertIn(("dht1:SDA", "esp:4"), edges)
        self.assertIn(("ldr1:AO", "esp:35"), edges)
        self.assertIn(("relay1:IN", "esp:25"), edges)
        self.assertIn(("r1:2", "esp:26"), edges)

    def test_libraries_txt_contains_dht(self):
        libs = LIBRARIES_PATH.read_text(encoding="utf-8")
        self.assertIn("DHT sensor library", libs)

    def test_sketch_contains_pins_safety_and_balanced_delimiters(self):
        code = SKETCH_PATH.read_text(encoding="utf-8")
        required_patterns = [
            r"#define\s+SOIL_PIN\s+34\b",
            r"#define\s+DHT_PIN\s+4\b",
            r"#define\s+LDR_PIN\s+35\b",
            r"#define\s+RELAY_PIN\s+25\b",
            r"#define\s+LED_PIN\s+26\b",
            r"#define\s+RELAY_ACTIVE_HIGH\s+true\b",
            r"#define\s+MAX_PUMP_RUNTIME_MS\s+10000UL\b",
            r"#define\s+MIN_PUMP_OFF_TIME_MS\s+5000UL\b",
            r"analogRead\(SOIL_PIN\)",
            r"analogRead\(LDR_PIN\)",
            r"isnan\(",
            r"triggerEmergencyStop",
            r"clearEmergencyStop",
        ]
        for pat in required_patterns:
            self.assertRegex(code, pat, f"Missing pattern in sketch.ino: {pat}")

        # Basic delimiter balance check ignoring comments and string/char literals
        stripped = re.sub(r"//.*", "", code)
        stripped = re.sub(r"/\*.*?\*/", "", stripped, flags=re.DOTALL)
        stripped = re.sub(r'"(?:\\.|[^"\\])*"', '""', stripped)
        stripped = re.sub(r"'(?:\\.|[^'\\])'", "''", stripped)
        self.assertEqual(stripped.count("{"), stripped.count("}"), "Unbalanced curly braces")
        self.assertEqual(stripped.count("("), stripped.count(")"), "Unbalanced parentheses")


class TestPhase3IrrigationLogic(unittest.TestCase):
    def test_hysteresis_and_thresholds(self):
        ctrl = IrrigationControllerModel()
        # Starts OFF at 50% (hysteresis band)
        self.assertFalse(ctrl.step(2000, 50, True))
        # Drops to 35% -> turns ON
        self.assertTrue(ctrl.step(4000, 35, True))
        # Rises into hysteresis band (50%) -> remains ON
        self.assertTrue(ctrl.step(6000, 50, True))
        # Reaches wet threshold (65%) -> turns OFF
        self.assertFalse(ctrl.step(8000, 65, True))
        # Drops into hysteresis band (50%) -> remains OFF
        self.assertFalse(ctrl.step(10000, 50, True))

    def test_max_runtime_and_min_off_cooldown(self):
        ctrl = IrrigationControllerModel()
        self.assertTrue(ctrl.step(2000, 20, True))
        # At 11.999s (9.999s elapsed) still ON
        self.assertTrue(ctrl.step(11999, 20, True))
        # At 12.000s (10.000s elapsed) forced OFF
        self.assertFalse(ctrl.step(12000, 20, True))
        self.assertIn("Max runtime", ctrl.reason)
        # At 16.999s (4.999s OFF) cooldown blocks restart even though soil is dry
        self.assertFalse(ctrl.step(16999, 20, True))
        self.assertIn("Cooldown", ctrl.reason)
        # At 17.000s (5.000s OFF) allowed to turn ON again
        self.assertTrue(ctrl.step(17000, 20, True))

    def test_invalid_sensor_forces_pump_off(self):
        ctrl = IrrigationControllerModel()
        self.assertTrue(ctrl.step(2000, 20, True))
        self.assertFalse(ctrl.step(4000, 20, False))
        self.assertIn("Invalid sensor", ctrl.reason)

    def test_emergency_stop_latch_and_reset(self):
        ctrl = IrrigationControllerModel()
        self.assertTrue(ctrl.step(2000, 20, True))
        ctrl.trigger_estop(4000)
        self.assertFalse(ctrl.pump_on)
        # Stays OFF even when soil is dry and sensors are valid
        self.assertFalse(ctrl.step(15000, 10, True))
        # Clear estop starts 5s cooldown
        ctrl.clear_estop(16000)
        self.assertFalse(ctrl.step(18000, 10, True))
        self.assertTrue(ctrl.step(21000, 10, True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
