from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.services.arduino_channel import ArduinoCommandChannel, get_arduino_channel


def test_channel_delivers_each_command_once() -> None:
    channel = ArduinoCommandChannel()
    queued = channel.enqueue("pixels_state", "breathing")

    delivered = channel.poll("unoq-01")

    assert delivered is not None
    assert delivered["command_id"] == queued["command_id"]
    assert delivered["command"] == "pixels_state"
    assert channel.poll("unoq-01") is None


def test_polling_api_returns_queued_command() -> None:
    channel = get_arduino_channel()
    channel.reset()
    client = TestClient(app)

    queued = client.post(
        "/api/v1/devices/arduino/commands",
        json={"command": "pixels_state", "value": "calm"},
    )
    assert queued.status_code == 202

    response = client.get("/api/v1/devices/arduino/commands/next?device_id=unoq-01")
    assert response.status_code == 200
    assert response.json()["command"]["command"] == "pixels_state"
    assert response.json()["command"]["value"] == "calm"
