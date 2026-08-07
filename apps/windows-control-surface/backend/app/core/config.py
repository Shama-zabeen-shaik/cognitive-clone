"""Application settings, loaded from environment variables (.env) with
documented safe defaults. No secrets are committed; see .env.example.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.paths import backend_root


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(backend_root() / ".env"),
        env_prefix="SEVENTH_SENSE_",
        extra="ignore",
    )

    app_name: str = "Seventh Sense ML API"
    environment: str = "development"
    host: str = "127.0.0.1"
    port: int = 8420
    cors_allow_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4177",
        "http://127.0.0.1:4177",
        "http://192.168.1.81:4177",
    ]

    feature_schema_version: str = "1.0.0"

    # Demo/live mode is a device-level default only; each device can still be
    # toggled independently (see docs/demo-mode-vs-live-mode.md).
    default_source_mode: str = "simulated"

    log_level: str = "INFO"

    # Android phone device channel (app/api/devices.py). If unset, a random
    # token is generated per-process and logged once at first use — see
    # device_channel.get_pairing_token(). Set explicitly for a stable value
    # across restarts during a demo.
    device_pairing_token: str | None = None
    device_command_ack_timeout_seconds: float = 15.0

    # Bluetooth RFCOMM bridge (app/services/bluetooth_bridge.py).
    # Set to true to accept phone connections over Bluetooth Classic (no USB
    # cable required). Requires pybluez2 to be installed and a Bluetooth
    # adapter to be present. Disabled by default so the app starts cleanly
    # on machines without Bluetooth hardware.
    bluetooth_enabled: bool = False

    # Arduino UNO Q command endpoint. This is a LAN-local, non-cloud path
    # exposed by the board app for synchronized ambient support.
    arduino_command_url: str = "http://192.168.1.254:8765/command"
    arduino_command_token: str | None = None


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
