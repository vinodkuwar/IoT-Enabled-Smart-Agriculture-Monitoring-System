"""Pydantic schemas for API requests and MQTT JSON payload validation."""

from __future__ import annotations

import math
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator


VALID_COMMANDS = {"PUMP_ON", "PUMP_OFF", "AUTO", "STOP", "RESET"}


class CommandRequest(BaseModel):
    command: str = Field(..., description="One of: PUMP_ON, PUMP_OFF, AUTO, STOP, RESET")
    node_id: str = Field(default="node1", min_length=1, max_length=64)

    @field_validator("command")
    @classmethod
    def validate_command(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in VALID_COMMANDS:
            allowed = ", ".join(sorted(VALID_COMMANDS))
            raise ValueError(f"Unsupported command '{value}'. Allowed: {allowed}")
        return normalized

    @field_validator("node_id")
    @classmethod
    def validate_node_id(cls, value: str) -> str:
        normalized = value.strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", normalized):
            raise ValueError("node_id may only contain letters, digits, '-' and '_'")
        return normalized


class SensorTelemetryPayload(BaseModel):
    node: str = Field(default="node1", min_length=1, max_length=64)
    soil_raw: int = Field(..., ge=0, le=4095)
    soil_pct: float = Field(..., ge=0.0, le=100.0)
    ldr_raw: int = Field(..., ge=0, le=4095)
    temperature: float | None = None
    humidity: float | None = None
    sensors_valid: bool = True
    pump_on: bool = False
    mode: str = Field(default="AUTO", min_length=1, max_length=32)
    emergency_stop: bool = False
    uptime_s: int | None = Field(default=None, ge=0)

    @field_validator("temperature", "humidity", "soil_pct")
    @classmethod
    def reject_non_finite(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("Numeric sensor values must be finite")
        return value


class DeviceStatusPayload(BaseModel):
    node: str = Field(default="node1", min_length=1, max_length=64)
    pump: Literal["ON", "OFF"]
    led: Literal["ON", "OFF"] = "OFF"
    mode: str = Field(default="AUTO", min_length=1, max_length=32)
    emergency_stop: bool = False
    reason: str | None = Field(default=None, max_length=256)
    runtime_s: int = Field(default=0, ge=0)
    cooldown_remaining_s: int = Field(default=0, ge=0)

    @field_validator("pump", "led", mode="before")
    @classmethod
    def normalize_on_off(cls, value: object) -> str:
        if isinstance(value, bool):
            return "ON" if value else "OFF"
        if isinstance(value, str):
            upper = value.strip().upper()
            if upper in {"ON", "OFF"}:
                return upper
        raise ValueError("Expected 'ON' or 'OFF'")
