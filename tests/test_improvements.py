"""Regression tests for configuration, validation, and command-history integration fixes."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

import backend.config as config_module
from backend.config import Settings
from backend.main import create_app
from backend.mqtt_service import MQTTService
from backend.schemas import CommandRequest
from database.db import get_command_history, get_device_status, init_db, update_availability


class ConfigImprovementsTest(unittest.TestCase):
    def test_topic_defaults_follow_configured_node_id(self) -> None:
        env = {
            "MQTT_NODE_ID": "node7",
            "MQTT_BROKER_PORT": "1883",
            "MQTT_ENABLED": "false",
        }
        with patch.dict(config_module.os.environ, env, clear=False), patch.object(
            config_module, "load_env_file", lambda *args, **kwargs: None
        ):
            settings = Settings.from_env()
        self.assertEqual(settings.mqtt_node_id, "node7")
        self.assertEqual(settings.mqtt_topic_data, "farm/node7/data")
        self.assertEqual(settings.mqtt_topic_status, "farm/node7/status")
        self.assertEqual(settings.mqtt_topic_command, "farm/node7/command")
        self.assertEqual(settings.mqtt_topic_availability, "farm/node7/availability")

    def test_invalid_mqtt_port_falls_back_to_default(self) -> None:
        env = {"MQTT_BROKER_PORT": "not-a-number", "MQTT_ENABLED": "false"}
        with patch.dict(config_module.os.environ, env, clear=False), patch.object(
            config_module, "load_env_file", lambda *args, **kwargs: None
        ):
            settings = Settings.from_env()
        self.assertEqual(settings.mqtt_broker_port, 1883)


class SchemaValidationTest(unittest.TestCase):
    def test_node_id_rejects_topic_injection(self) -> None:
        with self.assertRaises(ValidationError):
            CommandRequest(command="STOP", node_id="node1/../other/#")
        valid = CommandRequest(command="stop", node_id="node_2-A")
        self.assertEqual(valid.command, "STOP")
        self.assertEqual(valid.node_id, "node_2-A")


class BackendImprovementsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "improvements.db"
        self.settings = Settings(
            mqtt_enabled=False,
            database_path=self.db_path,
            mqtt_node_id="node1",
        )
        self.service = MQTTService(self.settings)
        self.app = create_app(settings=self.settings, mqtt_service=self.service)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_telemetry_refreshes_availability_and_command_history_is_exposed(self) -> None:
        init_db(self.db_path)
        update_availability(self.db_path, node_id="node1", availability="offline")
        self.assertEqual(get_device_status(self.db_path, "node1")["availability"], "offline")

        telemetry = json.dumps(
            {
                "node": "node1",
                "soil_raw": 1500,
                "soil_pct": 42,
                "ldr_raw": 800,
                "temperature": 24.0,
                "humidity": 51.0,
                "sensors_valid": True,
                "pump_on": False,
                "mode": "AUTO",
                "emergency_stop": False,
                "uptime_s": 5,
            }
        )
        self.assertTrue(self.service.handle_message("farm/node1/data", telemetry))
        self.assertEqual(get_device_status(self.db_path, "node1")["availability"], "online")

        with TestClient(self.app) as client:
            response = client.post("/api/commands", json={"command": "STOP"})
            self.assertEqual(response.status_code, 503)
            history = client.get("/api/commands/history")
            self.assertEqual(history.status_code, 200)
            body = history.json()
            self.assertEqual(body["count"], 1)
            self.assertEqual(body["commands"][0]["command"], "STOP")
            self.assertFalse(body["commands"][0]["published"])
            self.assertEqual(len(get_command_history(self.db_path, node_id="node1")), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
