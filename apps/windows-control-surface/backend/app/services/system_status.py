"""System/device status + runtime diagnostics, backing
GET /api/v1/system/status (SYSTEM STATUS dashboard page)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.data.adapters import ADAPTER_REGISTRY
from app.inference.backend import OnnxRuntimeBackend, QualcommBackend, SklearnBackend
from app.models import registry
from app.schemas.models import TargetName
from app.services.live_state import get_live_state_service
from app.services.websocket_hub import hub

_DIAGNOSTIC_BACKENDS = [SklearnBackend(), OnnxRuntimeBackend(), QualcommBackend()]


def build_system_status(session: Session) -> dict:
    live = get_live_state_service()

    db_ok = True
    try:
        session.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_ok = False

    active_models = {}
    for target in TargetName:
        model = registry.get_active_model(session, target.value)
        active_models[target.value] = model.model_id if model else None

    now = datetime.now(UTC)
    devices = live.device_state_list()
    latest_signal_ts = max((d.last_event_timestamp for d in devices if d.last_event_timestamp), default=None)
    known_device_types = {"laptop", "phone", "rb3_vision", "arduino", "watch"}
    present_types = {d.device_type.value for d in devices if d.connected}
    missing_sensors = sorted(known_device_types - present_types)

    from app.simulation.engine import get_simulation_engine

    sim = get_simulation_engine()

    return {
        "backend_status": "ok",
        "active_models": active_models,
        "websocket": {"status": "ok", "connection_count": hub.connection_count},
        "database": {"status": "ok" if db_ok else "unreachable"},
        "device_adapters": {
            "dataset_adapters_available": list(ADAPTER_REGISTRY.keys()),
            "device_states": [d.model_dump() for d in devices],
        },
        "latest_signal_timestamp": latest_signal_ts,
        "missing_sensors": missing_sensors,
        "simulation": sim.status(),
        "runtime_diagnostics": {
            "available_providers": [b.status() for b in _DIAGNOSTIC_BACKENDS],
            "selected_provider": live.inference_backend.status(),
        },
        "generated_at": now,
    }
