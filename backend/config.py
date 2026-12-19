"""Environment-based configuration for the Smart Agriculture FastAPI backend."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent


def load_env_file(env_path: Path | None = None) -> None:
    """Load key=value pairs from .env into os.environ without overwriting existing vars."""
    target = env_path or (ROOT_DIR / ".env")
    if not target.is_file():
        return
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv(target, override=False)
        return
    except ImportError:
        pass

    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def _parse_bool(raw: str | None, default: bool = True) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _parse_port(raw: str | None, default: int = 1883) -> int:
    """Parse an MQTT port without letting a bad env value crash startup."""
    if raw is None:
        return default
    try:
        port = int(raw.strip())
    except (TypeError, ValueError):
        return default
    return port if 1 <= port <= 65535 else default


@dataclass
class Settings:
    mqtt_broker_host: str = "localhost"
    mqtt_broker_port: int = 1883
    mqtt_username: str = ""
    mqtt_password: str = ""
    mqtt_client_id: str = "smart-agri-backend"
    mqtt_node_id: str = "node1"
    mqtt_enabled: bool = True

    mqtt_topic_data: str = "farm/node1/data"
    mqtt_topic_status: str = "farm/node1/status"
    mqtt_topic_command: str = "farm/node1/command"
    mqtt_topic_availability: str = "farm/node1/availability"

    database_path: Path = field(default_factory=lambda: ROOT_DIR / "database" / "smart_agri.db")
    cors_origins: list[str] = field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:5173",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5173",
        ]
    )

    @classmethod
    def from_env(cls) -> "Settings":
        load_env_file()
        node_id = os.getenv("MQTT_NODE_ID", "node1").strip() or "node1"
        db_raw = os.getenv("DATABASE_PATH", "database/smart_agri.db")
        db_path = Path(db_raw)
        if not db_path.is_absolute():
            db_path = ROOT_DIR / db_path

        cors_raw = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://localhost:5173,http://127.0.0.1:3000,http://127.0.0.1:5173",
        )
        cors_origins = [origin.strip() for origin in cors_raw.split(",") if origin.strip()]

        return cls(
            mqtt_broker_host=os.getenv("MQTT_BROKER_HOST", "localhost"),
            mqtt_broker_port=_parse_port(os.getenv("MQTT_BROKER_PORT")),
            mqtt_username=os.getenv("MQTT_USERNAME", ""),
            mqtt_password=os.getenv("MQTT_PASSWORD", ""),
            mqtt_client_id=os.getenv("MQTT_CLIENT_ID", "smart-agri-backend"),
            mqtt_node_id=node_id,
            mqtt_enabled=_parse_bool(os.getenv("MQTT_ENABLED"), default=True),
            mqtt_topic_data=os.getenv("MQTT_TOPIC_DATA", f"farm/{node_id}/data"),
            mqtt_topic_status=os.getenv("MQTT_TOPIC_STATUS", f"farm/{node_id}/status"),
            mqtt_topic_command=os.getenv("MQTT_TOPIC_COMMAND", f"farm/{node_id}/command"),
            mqtt_topic_availability=os.getenv("MQTT_TOPIC_AVAILABILITY", f"farm/{node_id}/availability"),
            database_path=db_path,
            cors_origins=cors_origins,
        )
