"""SQLite database initialization and parameterized query helpers."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_connection(db_path: str | Path) -> Iterator[sqlite3.Connection]:
    """Open and deterministically close a SQLite connection."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
    finally:
        conn.close()


def init_db(db_path: str | Path) -> None:
    """Create database tables and indexes if they do not exist."""
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_connection(db_path) as conn:
        conn.executescript(schema_sql)
        conn.commit()


def insert_sensor_reading(
    db_path: str | Path,
    *,
    node_id: str,
    soil_raw: int | None,
    soil_moisture: float | None,
    temperature: float | None,
    humidity: float | None,
    light_level: int | None,
    sensors_valid: bool,
    pump_state: str | None,
    mode: str | None,
    emergency_stop: bool,
    uptime_s: int | None,
    recorded_at: str | None = None,
) -> int:
    """Insert a sensor reading and update latest sensor fields in device_status."""
    ts = recorded_at or utc_now_iso()
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO sensor_readings (
                node_id, soil_raw, soil_moisture, temperature, humidity,
                light_level, sensors_valid, pump_state, mode,
                emergency_stop, uptime_s, recorded_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                node_id,
                soil_raw,
                soil_moisture,
                temperature,
                humidity,
                light_level,
                1 if sensors_valid else 0,
                pump_state,
                mode,
                1 if emergency_stop else 0,
                uptime_s,
                ts,
            ),
        )
        reading_id = int(cursor.lastrowid)

        conn.execute(
            """
            INSERT INTO device_status (
                node_id, availability, pump_state, led_state, mode,
                emergency_stop, last_soil_moisture, last_soil_raw,
                last_temperature, last_humidity, last_light_level, updated_at
            ) VALUES (?, 'online', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(node_id) DO UPDATE SET
                availability = 'online',
                pump_state = COALESCE(excluded.pump_state, device_status.pump_state),
                led_state = COALESCE(excluded.led_state, device_status.led_state),
                mode = COALESCE(excluded.mode, device_status.mode),
                emergency_stop = excluded.emergency_stop,
                last_soil_moisture = excluded.last_soil_moisture,
                last_soil_raw = excluded.last_soil_raw,
                last_temperature = excluded.last_temperature,
                last_humidity = excluded.last_humidity,
                last_light_level = excluded.last_light_level,
                updated_at = excluded.updated_at
            """,
            (
                node_id,
                pump_state or "OFF",
                pump_state or "OFF",
                mode or "AUTO",
                1 if emergency_stop else 0,
                soil_moisture,
                soil_raw,
                temperature,
                humidity,
                light_level,
                ts,
            ),
        )
        conn.commit()
    return reading_id


def upsert_device_status(
    db_path: str | Path,
    *,
    node_id: str,
    pump_state: str,
    led_state: str,
    mode: str,
    emergency_stop: bool,
    reason: str | None = None,
    runtime_s: int = 0,
    cooldown_remaining_s: int = 0,
    updated_at: str | None = None,
) -> None:
    """Insert or update pump/device status from MQTT status messages."""
    ts = updated_at or utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO device_status (
                node_id, availability, pump_state, led_state, mode,
                emergency_stop, reason, runtime_s, cooldown_remaining_s, updated_at
            ) VALUES (?, 'online', ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(node_id) DO UPDATE SET
                pump_state = excluded.pump_state,
                led_state = excluded.led_state,
                mode = excluded.mode,
                emergency_stop = excluded.emergency_stop,
                reason = excluded.reason,
                runtime_s = excluded.runtime_s,
                cooldown_remaining_s = excluded.cooldown_remaining_s,
                updated_at = excluded.updated_at
            """,
            (
                node_id,
                pump_state,
                led_state,
                mode,
                1 if emergency_stop else 0,
                reason,
                runtime_s,
                cooldown_remaining_s,
                ts,
            ),
        )
        conn.commit()


def update_availability(
    db_path: str | Path,
    *,
    node_id: str,
    availability: str,
    updated_at: str | None = None,
) -> None:
    """Update online/offline availability for a node."""
    ts = updated_at or utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO device_status (node_id, availability, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(node_id) DO UPDATE SET
                availability = excluded.availability,
                updated_at = excluded.updated_at
            """,
            (node_id, availability, ts),
        )
        conn.commit()


def insert_command_history(
    db_path: str | Path,
    *,
    node_id: str,
    command: str,
    topic: str,
    source: str = "api",
    published: bool = False,
    status_message: str | None = None,
    created_at: str | None = None,
) -> int:
    """Record a command attempt in command_history."""
    ts = created_at or utc_now_iso()
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO command_history (
                node_id, command, topic, source, published, status_message, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                node_id,
                command,
                topic,
                source,
                1 if published else 0,
                status_message,
                ts,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def _row_to_sensor_dict(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["sensors_valid"] = bool(data.get("sensors_valid", 0))
    data["emergency_stop"] = bool(data.get("emergency_stop", 0))
    return data


def get_latest_sensor_reading(db_path: str | Path, node_id: str = "node1") -> dict[str, Any] | None:
    """Fetch the most recent sensor reading for a node."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT * FROM sensor_readings
            WHERE node_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (node_id,),
        ).fetchone()
        return _row_to_sensor_dict(row) if row else None


def get_sensor_history(
    db_path: str | Path,
    *,
    node_id: str = "node1",
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Fetch recent historical sensor readings ordered newest-first."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM sensor_readings
            WHERE node_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (node_id, limit),
        ).fetchall()
        return [_row_to_sensor_dict(r) for r in rows]


def get_device_status(db_path: str | Path, node_id: str = "node1") -> dict[str, Any] | None:
    """Fetch current status record for a node."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM device_status WHERE node_id = ?",
            (node_id,),
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["emergency_stop"] = bool(data.get("emergency_stop", 0))
        return data


def get_command_history(
    db_path: str | Path,
    *,
    node_id: str = "node1",
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Fetch recent commands for a node."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM command_history
            WHERE node_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (node_id, limit),
        ).fetchall()
        result = []
        for r in rows:
            item = dict(r)
            item["published"] = bool(item.get("published", 0))
            result.append(item)
        return result
