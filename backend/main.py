"""FastAPI application for Smart Agriculture Monitoring & Controlling System."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.config import Settings
from backend.mqtt_service import MQTTService
from backend.schemas import CommandRequest
from database.db import (
    get_command_history,
    get_device_status,
    get_latest_sensor_reading,
    get_sensor_history,
    init_db,
    insert_command_history,
    utc_now_iso,
)


def create_app(
    settings: Settings | None = None,
    mqtt_service: MQTTService | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app_settings = settings or Settings.from_env()
    service = mqtt_service or MQTTService(app_settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db(app_settings.database_path)
        service.start()
        try:
            yield
        finally:
            service.stop()

    application = FastAPI(
        title="Smart Agriculture Monitoring & Controlling API",
        version="1.0.0",
        description="FastAPI + SQLite + MQTT backend for ESP32 Smart Agriculture System",
        lifespan=lifespan,
    )

    application.state.settings = app_settings
    application.state.mqtt_service = service

    application.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/")
    def health_check() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "smart-agriculture-backend",
            "database_ready": app_settings.database_path.is_file(),
            "mqtt_connected": service.connected,
            "mqtt_status": "connected" if service.connected else (service.last_error or "disconnected"),
            "last_mqtt_message_at": service.last_message_at,
            "mqtt_invalid_message_count": service.invalid_message_count,
            "timestamp": utc_now_iso(),
        }

    @application.get("/api/status")
    def read_system_status(
        node_id: str = Query(default=app_settings.mqtt_node_id, min_length=1, max_length=64),
    ) -> dict[str, Any]:
        status_row = get_device_status(app_settings.database_path, node_id=node_id)
        latest_sensor = get_latest_sensor_reading(app_settings.database_path, node_id=node_id)
        return {
            "node_id": node_id,
            "mqtt_connected": service.connected,
            "mqtt_status": "connected" if service.connected else (service.last_error or "disconnected"),
            "last_mqtt_message_at": service.last_message_at,
            "mqtt_invalid_message_count": service.invalid_message_count,
            "availability": status_row["availability"] if status_row else "unknown",
            "pump_state": status_row["pump_state"] if status_row else "OFF",
            "led_state": status_row["led_state"] if status_row else "OFF",
            "mode": status_row["mode"] if status_row else "AUTO",
            "emergency_stop": status_row["emergency_stop"] if status_row else False,
            "reason": status_row["reason"] if status_row else None,
            "runtime_s": status_row["runtime_s"] if status_row else 0,
            "cooldown_remaining_s": status_row["cooldown_remaining_s"] if status_row else 0,
            "latest_sensor": latest_sensor,
            "updated_at": status_row["updated_at"] if status_row else None,
        }

    @application.get("/api/sensors/latest")
    def read_latest_sensors(
        node_id: str = Query(default=app_settings.mqtt_node_id, min_length=1, max_length=64),
    ) -> dict[str, Any]:
        latest = get_latest_sensor_reading(app_settings.database_path, node_id=node_id)
        return {
            "node_id": node_id,
            "has_data": latest is not None,
            "reading": latest,
        }

    @application.get("/api/sensors/history")
    def read_sensor_history(
        node_id: str = Query(default=app_settings.mqtt_node_id, min_length=1, max_length=64),
        limit: int = Query(default=50, ge=1, le=500),
    ) -> dict[str, Any]:
        readings = get_sensor_history(app_settings.database_path, node_id=node_id, limit=limit)
        return {
            "node_id": node_id,
            "count": len(readings),
            "readings": readings,
        }

    @application.post("/api/commands")
    def send_command(payload: CommandRequest) -> dict[str, Any]:
        topic = (
            app_settings.mqtt_topic_command
            if payload.node_id == app_settings.mqtt_node_id
            else f"farm/{payload.node_id}/command"
        )
        published, message = service.publish_command(payload.command, topic=topic)
        cmd_id = insert_command_history(
            app_settings.database_path,
            node_id=payload.node_id,
            command=payload.command,
            topic=topic,
            source="api",
            published=published,
            status_message=message,
        )
        if not published:
            raise HTTPException(
                status_code=503,
                detail={
                    "message": message,
                    "command_id": cmd_id,
                    "command": payload.command,
                    "recorded": True,
                },
            )
        return {
            "status": "published",
            "command_id": cmd_id,
            "node_id": payload.node_id,
            "command": payload.command,
            "topic": topic,
            "message": message,
        }

    @application.get("/api/commands/history")
    def read_command_history(
        node_id: str = Query(default=app_settings.mqtt_node_id, min_length=1, max_length=64),
        limit: int = Query(default=20, ge=1, le=100),
    ) -> dict[str, Any]:
        commands = get_command_history(app_settings.database_path, node_id=node_id, limit=limit)
        return {
            "node_id": node_id,
            "count": len(commands),
            "commands": commands,
        }

    return application


app = create_app()
