from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import app.services.device_channel as device_channel_module
from app.main import app


@pytest.fixture(autouse=True)
def _reset_phone_channel():
    device_channel_module._channel = None
    yield
    device_channel_module._channel = None


def _pairing_token(client: TestClient) -> str:
    resp = client.get("/api/v1/devices/pairing-token")
    assert resp.status_code == 200
    return resp.json()["pairing_token"]


def _register(ws, token: str, device_id: str = "phone-test-1") -> dict:
    ws.send_json(
        {
            "type": "register",
            "schemaVersion": "1.0",
            "deviceId": device_id,
            "deviceName": "Test Phone",
            "manufacturer": "Google",
            "model": "Pixel Test",
            "androidVersion": "14",
            "appVersion": "0.1.0",
            "abi": "arm64-v8a",
            "connectionMode": "usb_adb",
            "pairingToken": token,
            "capabilities": [],
        }
    )
    return ws.receive_json()


def test_registration_rejects_wrong_pairing_token():
    with TestClient(app) as client:
        with client.websocket_connect("/api/v1/devices/phone/ws") as ws:
            ack = _register(ws, token="not-the-real-token")
            assert ack["accepted"] is False
            assert ack["reason"] == "invalid_pairing_token"


def test_registration_accepted_and_visible_in_state():
    with TestClient(app) as client:
        token = _pairing_token(client)
        with client.websocket_connect("/api/v1/devices/phone/ws") as ws:
            ack = _register(ws, token)
            assert ack["accepted"] is True
            assert ack["sessionId"]
            assert ack["sessionToken"]

            state = client.get("/api/v1/devices/phone/state").json()
            assert state["connected"] is True
            assert state["device_id"] == "phone-test-1"


def test_event_accepted_and_ingested_into_signal_history():
    device_id = f"phone-test-{uuid4()}"
    event_id = str(uuid4())
    with TestClient(app) as client:
        token = _pairing_token(client)
        with client.websocket_connect("/api/v1/devices/phone/ws") as ws:
            ack = _register(ws, token, device_id=device_id)
            ws.send_json(
                {
                    "type": "event",
                    "schemaVersion": "1.0",
                    "eventId": event_id,
                    "eventType": "context.notification_load",
                    "timestamp": datetime.now(UTC).isoformat(),
                    "deviceId": device_id,
                    "sessionId": ack["sessionId"],
                    "sessionToken": ack["sessionToken"],
                    "sequenceNumber": 1,
                    "source": "android_phone",
                    "payload": {"signal_type": "notification_load_score", "value": 0.4},
                }
            )
            event_ack = ws.receive_json()
            assert event_ack["eventId"] == event_id
            assert event_ack["status"] == "accepted"

        history = client.get(
            "/api/v1/signals/history", params={"device_id": device_id, "signal_type": "notification_load_score"}
        ).json()
        assert len(history) == 1
        assert history[0]["value"] == 0.4
        assert history[0]["device_type"] == "phone"


def test_duplicate_event_id_rejected():
    event_id = str(uuid4())
    with TestClient(app) as client:
        token = _pairing_token(client)
        with client.websocket_connect("/api/v1/devices/phone/ws") as ws:
            ack = _register(ws, token)
            frame = {
                "type": "event",
                "eventId": event_id,
                "eventType": "context.notification_load",
                "timestamp": datetime.now(UTC).isoformat(),
                "deviceId": "phone-test-1",
                "sessionId": ack["sessionId"],
                "sessionToken": ack["sessionToken"],
                "sequenceNumber": 1,
                "payload": {"signal_type": "notification_load_score", "value": 0.1},
            }
            ws.send_json(frame)
            first = ws.receive_json()
            assert first["status"] == "accepted"

            ws.send_json(frame)
            second = ws.receive_json()
            assert second["status"] == "duplicate"


def test_persisted_event_replay_after_reconnect_is_acked_without_disconnect():
    device_id = f"phone-replay-{uuid4()}"
    event_id = str(uuid4())
    timestamp = datetime.now(UTC).isoformat()

    def event_frame(ack: dict, current_event_id: str, sequence_number: int) -> dict:
        return {
            "type": "event",
            "eventId": current_event_id,
            "eventType": "context.device",
            "timestamp": timestamp,
            "deviceId": device_id,
            "sessionId": ack["sessionId"],
            "sessionToken": ack["sessionToken"],
            "sequenceNumber": sequence_number,
            "payload": {"signal_type": "battery_percent", "value": 81.0},
        }

    with TestClient(app) as client:
        token = _pairing_token(client)
        with client.websocket_connect("/api/v1/devices/phone/ws") as first_ws:
            first_ack = _register(first_ws, token, device_id=device_id)
            first_ws.send_json(event_frame(first_ack, event_id, 1))
            assert first_ws.receive_json()["status"] == "accepted"

        with client.websocket_connect("/api/v1/devices/phone/ws") as second_ws:
            second_ack = _register(second_ws, token, device_id=device_id)
            second_ws.send_json(event_frame(second_ack, event_id, 1))
            assert second_ws.receive_json()["status"] == "duplicate"

            # A persisted duplicate must not tear down the socket; the next
            # new event on the same connection is still accepted.
            second_ws.send_json(event_frame(second_ack, str(uuid4()), 2))
            assert second_ws.receive_json()["status"] == "accepted"


def test_command_dispatch_without_connected_phone_returns_409():
    with TestClient(app) as client:
        resp = client.post("/api/v1/devices/phone/commands", json={"commandType": "PING"})
        assert resp.status_code == 409


def test_command_dispatch_and_ack_round_trip():
    with TestClient(app) as client:
        token = _pairing_token(client)
        with client.websocket_connect("/api/v1/devices/phone/ws") as ws:
            _register(ws, token)

            resp = client.post("/api/v1/devices/phone/commands", json={"commandType": "START_BREATHING"})
            assert resp.status_code == 202
            command_id = resp.json()["command_id"]

            command_frame = ws.receive_json()
            assert command_frame["commandId"] == command_id
            assert command_frame["commandType"] == "START_BREATHING"

            status = client.get(f"/api/v1/devices/phone/commands/{command_id}").json()
            assert status["status"] == "pending"

            ws.send_json({"type": "command_ack", "commandId": command_id, "status": "COMPLETED", "detail": "done"})

        status = client.get(f"/api/v1/devices/phone/commands/{command_id}").json()
        assert status["status"] == "COMPLETED"
        assert status["detail"] == "done"


def test_heartbeat_updates_phone_state():
    with TestClient(app) as client:
        token = _pairing_token(client)
        with client.websocket_connect("/api/v1/devices/phone/ws") as ws:
            ack = _register(ws, token)
            ws.send_json(
                {
                    "type": "heartbeat",
                    "deviceId": "phone-test-1",
                    "sessionId": ack["sessionId"],
                    "sessionToken": ack["sessionToken"],
                    "queueSize": 3,
                }
            )
            import time

            time.sleep(0.05)  # heartbeat has no ack frame; give the server a moment to process
            state = client.get("/api/v1/devices/phone/state").json()
            assert state["queue_size_reported"] == 3


def test_disconnect_marks_phone_not_connected():
    with TestClient(app) as client:
        token = _pairing_token(client)
        with client.websocket_connect("/api/v1/devices/phone/ws") as ws:
            _register(ws, token)
        state = client.get("/api/v1/devices/phone/state").json()
        assert state["connected"] is False


def test_force_disconnect_without_connected_phone_returns_409():
    with TestClient(app) as client:
        resp = client.post("/api/v1/devices/phone/disconnect")
        assert resp.status_code == 409


def test_force_disconnect_closes_the_live_socket():
    with TestClient(app) as client:
        token = _pairing_token(client)
        with client.websocket_connect("/api/v1/devices/phone/ws") as ws:
            _register(ws, token)

            resp = client.post("/api/v1/devices/phone/disconnect")
            assert resp.status_code == 200
            assert resp.json() == {"disconnected": True}

            with pytest.raises(WebSocketDisconnect):
                ws.receive_json()

        state = client.get("/api/v1/devices/phone/state").json()
        assert state["connected"] is False
