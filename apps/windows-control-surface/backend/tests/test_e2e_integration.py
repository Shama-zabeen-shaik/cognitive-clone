"""End-to-end: sample dataset -> validate -> feature pipeline -> train ->
register -> activate -> inference -> dashboard state response."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.paths import sample_data_path
from app.main import app
from app.storage import db as storage_db
from app.storage.db import session_scope
from app.storage.orm import TrainingRunRecord


def test_full_vertical_slice(temp_db: Path):
    with TestClient(app) as client:
        dataset_path = str(sample_data_path())

        # 1. validate
        r = client.post(
            "/api/v1/datasets/validate", params={"dataset_path": dataset_path, "adapter": "generic_canonical_csv"}
        )
        assert r.status_code == 200
        assert r.json()["validation_report"]["passed"] is True

        # 2. train (feature pipeline runs inside training)
        r = client.post(
            "/api/v1/training/run",
            json={
                "dataset_path": dataset_path,
                "adapter": "generic_canonical_csv",
                "targets": ["overload_binary"],
                "algorithms": ["logistic_regression", "random_forest"],
                "split_strategy": "group_by_participant",
            },
        )
        assert r.status_code == 200
        run_id = r.json()["run_id"]

        # BackgroundTasks run after the response in TestClient's portal, so
        # poll briefly for the terminal status.
        import time

        status = None
        for _ in range(60):
            r = client.get(f"/api/v1/training/runs/{run_id}")
            status = r.json()
            if status["status"] in ("completed", "failed"):
                break
            time.sleep(0.5)
        assert status is not None
        assert status["status"] == "completed", status.get("error_message")
        assert len(status["produced_model_ids"]) == 2

        # 3. registered
        model_id = status["produced_model_ids"][0]
        r = client.get(f"/api/v1/models/{model_id}")
        assert r.status_code == 200

        # 4. activate
        r = client.post(f"/api/v1/models/{model_id}/activate")
        assert r.status_code == 200
        assert r.json()["active"] is True

        # 5. inference
        r = client.post("/api/v1/inference/predict", json={"features": {"context_switch_rate": 5.0}})
        assert r.status_code == 200
        predictions = {p["target"]: p for p in r.json()["predictions"]}
        assert predictions["overload_binary"]["model_id"] == model_id
        assert predictions["overload_binary"]["probability"] is not None

        # 6. dashboard state response
        r = client.get("/api/v1/dashboard/current-state")
        assert r.status_code == 200
        state = r.json()
        assert "cognitive_load" in state
        assert state["source_mode"] in ("live", "recorded", "simulated")

    # The lifespan hook must retain pytest's explicitly configured temporary
    # database rather than leaking the training run into the live registry.
    with session_scope() as session:
        assert session.get(TrainingRunRecord, run_id) is not None
    assert storage_db._engine is not None
    assert Path(storage_db._engine.url.database).resolve() == temp_db.resolve()
