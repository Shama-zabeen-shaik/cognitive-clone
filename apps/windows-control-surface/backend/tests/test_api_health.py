from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint():
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json() == {"status": "ok"}


def test_feature_schema_endpoint():
    with TestClient(app) as client:
        r = client.get("/api/v1/features/schema")
        assert r.status_code == 200
        body = r.json()
        assert body["version"] == "1.0.0"
        assert len(body["fields"]) > 0


def test_system_status_endpoint_shape():
    with TestClient(app) as client:
        r = client.get("/api/v1/system/status")
        assert r.status_code == 200
        body = r.json()
        assert "runtime_diagnostics" in body
        assert "simulation" in body
        assert body["runtime_diagnostics"]["selected_provider"]["name"] == "sklearn_cpu"
