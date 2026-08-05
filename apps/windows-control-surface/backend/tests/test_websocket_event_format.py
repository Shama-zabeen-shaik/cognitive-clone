from fastapi.testclient import TestClient

from app.main import app


def test_dashboard_state_broadcast_envelope_shape():
    with TestClient(app) as client:
        with client.websocket_connect("/api/v1/live") as ws:
            client.post(
                "/api/v1/signals/batch",
                json={
                    "events": [
                        {
                            "device_id": "laptop-primary",
                            "device_type": "laptop",
                            "timestamp": "2026-01-01T09:00:00Z",
                            "signal_type": "typing_rate",
                            "value": 180.0,
                            "source_mode": "simulated",
                        }
                    ]
                },
            )
            message = ws.receive_json()
            assert message["topic"] == "dashboard.state"
            assert "payload" in message
            assert "sent_at" in message
            assert "cognitive_load" in message["payload"]
            assert message["payload"]["source_mode"] == "simulated"

            inputs_message = ws.receive_json()
            assert inputs_message["topic"] == "signals.model-inputs"
            assert inputs_message["payload"]["features"]["typing_rate"] == 180.0
            assert inputs_message["payload"]["source_mode"] == "simulated"
            assert "generated_at" in inputs_message["payload"]
