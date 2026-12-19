"""MQTT subscriber/publisher service with graceful reconnect and SQLite persistence."""

from __future__ import annotations

import json
import logging
from typing import Any, Callable

from pydantic import ValidationError

from backend.config import Settings
from backend.schemas import DeviceStatusPayload, SensorTelemetryPayload
from database.db import (
    insert_sensor_reading,
    update_availability,
    upsert_device_status,
    utc_now_iso,
)


logger = logging.getLogger(__name__)


class MQTTService:
    """Manages Paho MQTT client lifecycle, incoming payload validation, and command publishing."""

    def __init__(
        self,
        settings: Settings,
        client_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.settings = settings
        self._client_factory = client_factory
        self.client: Any = None
        self.connected: bool = False
        self.last_error: str | None = None
        self.last_message_at: str | None = None
        self.invalid_message_count: int = 0

    def _build_client(self) -> Any:
        if self._client_factory is not None:
            return self._client_factory(self.settings.mqtt_client_id)

        import paho.mqtt.client as mqtt  # type: ignore

        if hasattr(mqtt, "CallbackAPIVersion"):
            return mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                client_id=self.settings.mqtt_client_id,
            )
        return mqtt.Client(client_id=self.settings.mqtt_client_id)

    def start(self) -> None:
        """Start MQTT background loop without crashing if broker or paho-mqtt is unavailable."""
        if not self.settings.mqtt_enabled:
            self.last_error = "MQTT disabled via configuration"
            return

        try:
            self.client = self._build_client()
        except ImportError:
            self.connected = False
            self.last_error = "paho-mqtt package is not installed"
            logger.warning("MQTT disabled: paho-mqtt is not installed.")
            return
        except Exception as exc:
            self.connected = False
            self.last_error = f"Failed to create MQTT client: {exc}"
            logger.warning(self.last_error)
            return

        if self.settings.mqtt_username:
            self.client.username_pw_set(
                self.settings.mqtt_username,
                self.settings.mqtt_password or None,
            )

        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

        try:
            if hasattr(self.client, "reconnect_delay_set"):
                self.client.reconnect_delay_set(min_delay=1, max_delay=30)
            self.client.connect_async(
                self.settings.mqtt_broker_host,
                self.settings.mqtt_broker_port,
                keepalive=60,
            )
            self.client.loop_start()
            self.last_error = None
        except Exception as exc:
            self.connected = False
            self.last_error = f"MQTT connection failed: {exc}"
            logger.warning(self.last_error)

    def stop(self) -> None:
        """Gracefully stop the MQTT client loop."""
        if self.client is not None:
            try:
                self.client.loop_stop()
                self.client.disconnect()
            except Exception:
                pass
        self.connected = False

    def _on_connect(self, client: Any, userdata: Any, flags: Any, reason_code: Any, *args: Any) -> None:
        code_val = getattr(reason_code, "value", reason_code)
        if code_val == 0:
            self.connected = True
            self.last_error = None
            client.subscribe(self.settings.mqtt_topic_data)
            client.subscribe(self.settings.mqtt_topic_status)
            client.subscribe(self.settings.mqtt_topic_availability)
            logger.info("Connected to MQTT broker and subscribed to node topics.")
        else:
            self.connected = False
            self.last_error = f"MQTT connect rejected (code={reason_code})"
            logger.warning(self.last_error)

    def _on_disconnect(self, client: Any, userdata: Any, *args: Any) -> None:
        self.connected = False
        self.last_error = "Disconnected from MQTT broker"
        logger.warning(self.last_error)

    def _on_message(self, client: Any, userdata: Any, msg: Any) -> None:
        self.handle_message(msg.topic, msg.payload)

    def handle_message(self, topic: str, payload: bytes | str) -> bool:
        """Validate and persist incoming MQTT messages. Returns True if valid and stored."""
        raw_text = payload.decode("utf-8", errors="replace") if isinstance(payload, (bytes, bytearray)) else str(payload)
        raw_text = raw_text.strip()
        if not raw_text:
            self.invalid_message_count += 1
            return False

        if topic == self.settings.mqtt_topic_availability:
            normalized = raw_text.lower()
            if normalized not in {"online", "offline"}:
                self.invalid_message_count += 1
                return False
            update_availability(
                self.settings.database_path,
                node_id=self.settings.mqtt_node_id,
                availability=normalized,
            )
            self.last_message_at = utc_now_iso()
            return True

        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError:
            self.invalid_message_count += 1
            logger.warning("Ignoring invalid JSON on topic %s", topic)
            return False

        if not isinstance(data, dict):
            self.invalid_message_count += 1
            return False

        if topic == self.settings.mqtt_topic_data:
            try:
                parsed = SensorTelemetryPayload.model_validate(data)
            except ValidationError:
                self.invalid_message_count += 1
                logger.warning("Ignoring invalid telemetry payload on %s", topic)
                return False

            insert_sensor_reading(
                self.settings.database_path,
                node_id=parsed.node,
                soil_raw=parsed.soil_raw,
                soil_moisture=parsed.soil_pct,
                temperature=parsed.temperature,
                humidity=parsed.humidity,
                light_level=parsed.ldr_raw,
                sensors_valid=parsed.sensors_valid,
                pump_state="ON" if parsed.pump_on else "OFF",
                mode=parsed.mode,
                emergency_stop=parsed.emergency_stop,
                uptime_s=parsed.uptime_s,
            )
            self.last_message_at = utc_now_iso()
            return True

        if topic == self.settings.mqtt_topic_status:
            try:
                parsed_status = DeviceStatusPayload.model_validate(data)
            except ValidationError:
                self.invalid_message_count += 1
                logger.warning("Ignoring invalid status payload on %s", topic)
                return False

            upsert_device_status(
                self.settings.database_path,
                node_id=parsed_status.node,
                pump_state=parsed_status.pump,
                led_state=parsed_status.led,
                mode=parsed_status.mode,
                emergency_stop=parsed_status.emergency_stop,
                reason=parsed_status.reason,
                runtime_s=parsed_status.runtime_s,
                cooldown_remaining_s=parsed_status.cooldown_remaining_s,
            )
            self.last_message_at = utc_now_iso()
            return True

        return False

    def publish_command(self, command: str, topic: str | None = None) -> tuple[bool, str]:
        """Publish a command string to the ESP32 command topic."""
        target_topic = topic or self.settings.mqtt_topic_command
        if self.client is None or not self.connected:
            reason = self.last_error or "MQTT broker is not connected"
            return False, reason

        try:
            info = self.client.publish(target_topic, command, qos=0, retain=False)
            rc = getattr(info, "rc", 0)
            if rc != 0:
                return False, f"MQTT publish failed (rc={rc})"
            return True, f"Command '{command}' published to {target_topic}"
        except Exception as exc:
            return False, f"MQTT publish error: {exc}"
