from datetime import UTC, datetime
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.main import app
from app.services.live_state import get_live_state_service
from app.storage.db import session_scope
from app.storage.orm import SignalEventRecord


def test_arduino_event_is_accepted_and_receives_a_physical_state_command() -> None:
    get_live_state_service().reset()
    event_id = f"arduino-flow-test-{uuid4().hex}"
    timestamp = datetime.now(UTC).isoformat()
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/signals/batch",
            json={
                "events": [
                    {
                        "event_id": event_id,
                        "device_id": "unoq-01",
                        "device_type": "arduino",
                        "timestamp": timestamp,
                        "signal_type": "distance.mm",
                        "value": 640.0,
                        "unit": "mm",
                        "quality": 1.0,
                        "source_mode": "live",
                    }
                ]
            },
        )

        assert response.status_code == 200
        assert response.json()["accepted"] == 1
        assert response.json()["commands"] == [{"name": "pixels_state", "value": 0}]

        history = client.get("/api/v1/signals/history?minutes=525600").json()
        raw_event = [
            item for item in history if item["device_id"] == "unoq-01" and item["signal_type"] == "distance.mm"
        ][-1]
        assert raw_event["signal_type"] == "distance.mm"
        assert raw_event["value"] == 640.0

        model_inputs = client.get("/api/v1/signals/model-inputs").json()["features"]
        assert model_inputs["screen_distance_mean_cm"] == 64.0
        assert model_inputs["screen_distance_min_cm"] == 64.0

    with session_scope() as session:
        session.execute(delete(SignalEventRecord).where(SignalEventRecord.event_id == event_id))


def test_third_button_calibrates_distance_and_receives_confirmation() -> None:
    get_live_state_service().reset()
    distance_event_id = f"arduino-distance-test-{uuid4().hex}"
    calibration_event_id = f"arduino-calibration-test-{uuid4().hex}"
    timestamp = datetime.now(UTC).isoformat()
    common = {
        "device_id": "unoq-01",
        "device_type": "arduino",
        "timestamp": timestamp,
        "quality": 1.0,
        "source_mode": "live",
    }

    with TestClient(app) as client:
        distance_response = client.post(
            "/api/v1/signals/batch",
            json={"events": [{
                **common,
                "event_id": distance_event_id,
                "signal_type": "distance.mm",
                "value": 600.0,
                "unit": "mm",
            }]},
        )
        assert distance_response.status_code == 200

        calibration_response = client.post(
            "/api/v1/signals/batch",
            json={"events": [{
                **common,
                "event_id": calibration_event_id,
                "signal_type": "button.calibrate_distance",
                "value": 1.0,
                "unit": None,
            }]},
        )

        assert calibration_response.status_code == 200
        assert calibration_response.json()["commands"] == [
            {"name": "pixels_state", "value": 0},
            {"name": "buzzer_pattern", "value": 2},
        ]
        features = client.get("/api/v1/signals/model-inputs").json()["features"]
        assert features["screen_distance_baseline_cm"] == 60.0
        assert features["screen_distance_personal_threshold_cm"] == 48.0

    with session_scope() as session:
        session.execute(
            delete(SignalEventRecord).where(
                SignalEventRecord.event_id.in_([distance_event_id, calibration_event_id])
            )
        )


def test_calibration_without_recent_distance_does_not_confirm() -> None:
    get_live_state_service().reset()
    event_id = f"arduino-empty-calibration-test-{uuid4().hex}"

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/signals/batch",
            json={"events": [{
                "event_id": event_id,
                "device_id": "unoq-01",
                "device_type": "arduino",
                "timestamp": datetime.now(UTC).isoformat(),
                "signal_type": "button.calibrate_distance",
                "value": 1.0,
                "unit": None,
                "quality": 1.0,
                "source_mode": "live",
            }]},
        )

        assert response.status_code == 200
        assert response.json()["commands"] == [{"name": "pixels_state", "value": 0}]
        assert "screen_distance_baseline_cm" not in client.get(
            "/api/v1/signals/model-inputs"
        ).json()["features"]

    with session_scope() as session:
        session.execute(delete(SignalEventRecord).where(SignalEventRecord.event_id == event_id))
