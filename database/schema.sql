-- SQLite schema for IoT-Enabled Smart Agriculture Monitoring and Controlling System

CREATE TABLE IF NOT EXISTS sensor_readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    node_id TEXT NOT NULL,
    soil_raw INTEGER,
    soil_moisture REAL,
    temperature REAL,
    humidity REAL,
    light_level INTEGER,
    sensors_valid INTEGER NOT NULL DEFAULT 1,
    pump_state TEXT,
    mode TEXT,
    emergency_stop INTEGER NOT NULL DEFAULT 0,
    uptime_s INTEGER,
    recorded_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sensor_readings_node_time
    ON sensor_readings (node_id, id DESC);

CREATE TABLE IF NOT EXISTS device_status (
    node_id TEXT PRIMARY KEY,
    availability TEXT NOT NULL DEFAULT 'unknown',
    pump_state TEXT NOT NULL DEFAULT 'OFF',
    led_state TEXT NOT NULL DEFAULT 'OFF',
    mode TEXT NOT NULL DEFAULT 'AUTO',
    emergency_stop INTEGER NOT NULL DEFAULT 0,
    reason TEXT,
    runtime_s INTEGER DEFAULT 0,
    cooldown_remaining_s INTEGER DEFAULT 0,
    last_soil_moisture REAL,
    last_soil_raw INTEGER,
    last_temperature REAL,
    last_humidity REAL,
    last_light_level INTEGER,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS command_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    node_id TEXT NOT NULL,
    command TEXT NOT NULL,
    topic TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'api',
    published INTEGER NOT NULL DEFAULT 0,
    status_message TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_command_history_node_time
    ON command_history (node_id, id DESC);
