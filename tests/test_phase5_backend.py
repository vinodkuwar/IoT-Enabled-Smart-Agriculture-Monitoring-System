"""Automated tests for Phase 5 FastAPI backend, SQLite database, and mocked MQTT client."""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app
from backend.mqtt_service import MQTTService
from database.db import (
    get_command_history,
    get_connection,
    get_device_status,
    get_latest_sensor_reading,
    get_sensor_history,
    init_db,
)


class MockPublishResult:
    def __init__(self, rc: int = 0) -> None:
        self.rc = rc


class MockMqttClient:
    """In-memory fake Paho MQTT client for deterministic offline testing."""

    def __init__(self, client_id: str = "", fail_connect: bool = False) -> None:
        self.client_id = client_id
        self.fail_connect = fail_connect
        self.subscriptions: list[str] = []
        self.published: list[tuple[str, str, int, bool]] = []
        self.on_connect = None
        self.on_disconnect = None
        self.on_message = None
        self.loop_started = False
        self.loop_stopped = False

    def username_pw_set(self, username: str, password: str | None = None) -> None:
        self.username = username
        self.password = password

    def reconnect_delay_set(self, min_delay: int = 1, max_delay: int = 120) -> None:
        pass

    def subscribe(self, topic: str) -> None:
        self.subscriptions.append(topic)

    def connect_async(self, host: str, port: int, keepalive: int = 60) -> None:
        self.host = host
        self.port = port

    def loop_start(self) -> None:
        self.loop_started = True
        if self.on_connect is not None:
            rc = 1 if self.fail_connect else 0
            self.on_connect(self, None, None, rc)

    def loop_stop(self) -> None:
        self.loop_stopped = True

    def disconnect(self) -> None:
        if self.on_disconnect is not None:
            self.on_disconnect(self, None, 0)

    def publish(self, topic: str, payload: str, qos: int = 0, retain: bool = False) -> MockPublishResult:
        self.published.append((topic, payload, qos, retain))
        return MockPublishResult(rc=0)


class TestPhase5Backend(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_smart_agri.db"
        self.settings = Settings(
            mqtt_broker_host="localhost",
            mqtt_broker_port=1883,
            mqtt_username="secret_user",
            mqtt_password="super_secret_password",
            mqtt_client_id="test-client",
            mqtt_node_id="node1",
            mqtt_enabled=True,
            database_path=self.db_path,
        )
        self.mock_client = MockMqttClient("test-client")
        self.mqtt_service = MQTTService(
            self.settings,
            client_factory=lambda cid: self.mock_client,
        )
        self.app = create_app(settings=self.settings, mqtt_service=self.mqtt_service)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_database_initialization_creates_all_tables(self) -> None:
        init_db(self.db_path)
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
            table_names = {row[0] for row in rows}
        self.assertTrue(
            {"sensor_readings", "device_status", "command_history"}.issubset(table_names)
        )

    def test_health_endpoint_and_no_secrets_exposed(self) -> None:
        with TestClient(self.app) as client:
            resp = client.get("/")
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertEqual(body["status"], "ok")
            self.assertTrue(body["database_ready"])
            self.assertTrue(body["mqtt_connected"])
            serialized = json.dumps(body)
            self.assertNotIn("super_secret_password", serialized)
            self.assertNotIn("secret_user", serialized)

    def test_sensor_insertion_and_api_retrieval(self) -> None:
        with TestClient(self.app) as client:
            # Empty before telemetry arrives
            empty_latest = client.get("/api/sensors/latest")
            self.assertEqual(empty_latest.status_code, 200)
            self.assertFalse(empty_latest.json()["has_data"])

            # Simulate ESP32 MQTT availability, telemetry, and status messages
            self.assertTrue(
                self.mqtt_service.handle_message("farm/node1/availability", b"online")
            )
            telemetry_1 = json.dumps(
                {
                    "node": "node1",
                    "soil_raw": 1200,
                    "soil_pct": 29,
                    "ldr_raw": 980,
                    "temperature": 25.5,
                    "humidity": 48.0,
                    "sensors_valid": True,
                    "pump_on": True,
                    "mode": "AUTO",
                    "emergency_stop": False,
                    "uptime_s": 10,
                }
            )
            telemetry_2 = json.dumps(
                {
                    "node": "node1",
                    "soil_raw": 2700,
                    "soil_pct": 66,
                    "ldr_raw": 1020,
                    "temperature": 24.8,
                    "humidity": 50.0,
                    "sensors_valid": True,
                    "pump_on": False,
                    "mode": "AUTO",
                    "emergency_stop": False,
                    "uptime_s": 20,
                }
            )
            status_msg = json.dumps(
                {
                    "node": "node1",
                    "pump": "OFF",
                    "led": "OFF",
                    "mode": "AUTO",
                    "emergency_stop": False,
                    "reason": "Soil reached wet threshold",
                    "runtime_s": 0,
                    "cooldown_remaining_s": 4,
                }
            )
            self.assertTrue(self.mqtt_service.handle_message("farm/node1/data", telemetry_1))
            self.assertTrue(self.mqtt_service.handle_message("farm/node1/data", telemetry_2))
            self.assertTrue(self.mqtt_service.handle_message("farm/node1/status", status_msg))

            latest_resp = client.get("/api/sensors/latest")
            self.assertEqual(latest_resp.status_code, 200)
            latest_body = latest_resp.json()
            self.assertTrue(latest_body["has_data"])
            self.assertEqual(latest_body["reading"]["soil_raw"], 2700)
            self.assertEqual(latest_body["reading"]["soil_moisture"], 66.0)
            self.assertEqual(latest_body["reading"]["temperature"], 24.8)
            self.assertEqual(latest_body["reading"]["light_level"], 1020)

            history_resp = client.get("/api/sensors/history?limit=10")
            self.assertEqual(history_resp.status_code, 200)
            history_body = history_resp.json()
            self.assertEqual(history_body["count"], 2)
            self.assertEqual(history_body["readings"][0]["soil_raw"], 2700)
            self.assertEqual(history_body["readings"][1]["soil_raw"], 1200)

            status_resp = client.get("/api/status")
            self.assertEqual(status_resp.status_code, 200)
            status_body = status_resp.json()
            self.assertEqual(status_body["availability"], "online")
            self.assertEqual(status_body["pump_state"], "OFF")
            self.assertEqual(status_body["cooldown_remaining_s"], 4)
            self.assertEqual(status_body["reason"], "Soil reached wet threshold")

            # Verify DB helpers directly too
            self.assertIsNotNone(get_latest_sensor_reading(self.db_path, "node1"))
            self.assertEqual(len(get_sensor_history(self.db_path, node_id="node1", limit=10)), 2)
            self.assertEqual(get_device_status(self.db_path, "node1")["availability"], "online")

    def test_invalid_mqtt_and_api_payload_handling(self) -> None:
        with TestClient(self.app) as client:
            # Malformed JSON and out-of-range fields must be rejected without crashing
            self.assertFalse(self.mqtt_service.handle_message("farm/node1/data", b"{bad json"))
            self.assertFalse(
                self.mqtt_service.handle_message(
                    "farm/node1/data",
                    json.dumps({"node": "node1", "soil_raw": 99999, "soil_pct": 50, "ldr_raw": 100}),
                )
            )
            self.assertFalse(self.mqtt_service.handle_message("farm/node1/availability", b"maybe"))
            self.assertEqual(self.mqtt_service.invalid_message_count, 3)

            # Invalid API command rejected with 422
            bad_cmd = client.post("/api/commands", json={"command": "EXPLODE"})
            self.assertEqual(bad_cmd.status_code, 422)

    def test_command_publishing_with_mocked_mqtt_and_disconnected_handling(self) -> None:
        with TestClient(self.app) as client:
            # Connected: command publishes to farm/node1/command and logs to command_history
            resp = client.post("/api/commands", json={"command": "pump_on"})
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertEqual(body["status"], "published")
            self.assertEqual(body["command"], "PUMP_ON")
            self.assertEqual(body["topic"], "farm/node1/command")
            self.assertEqual(
                self.mock_client.published[-1],
                ("farm/node1/command", "PUMP_ON", 0, False),
            )

            history = get_command_history(self.db_path, node_id="node1", limit=10)
            self.assertEqual(len(history), 1)
            self.assertTrue(history[0]["published"])
            self.assertEqual(history[0]["command"], "PUMP_ON")

            # Simulate MQTT disconnection gracefully -> 503 with recorded command attempt
            self.mock_client.disconnect()
            self.assertFalse(self.mqtt_service.connected)
            offline_resp = client.post("/api/commands", json={"command": "STOP"})
            self.assertEqual(offline_resp.status_code, 503)
            self.assertTrue(offline_resp.json()["detail"]["recorded"])

            history_after = get_command_history(self.db_path, node_id="node1", limit=10)
            self.assertEqual(len(history_after), 2)
            self.assertFalse(history_after[0]["published"])
            self.assertEqual(history_after[0]["command"], "STOP")


if __name__ == "__main__":
    unittest.main(verbosity=2)
