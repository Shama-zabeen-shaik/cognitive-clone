"""System/device status + runtime diagnostics, backing
GET /api/v1/system/status (SYSTEM STATUS dashboard page)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.data.adapters import ADAPTER_REGISTRY
from app.models import registry
from app.schemas.events import DeviceState, DeviceType, SourceMode
from app.services.device_channel import get_phone_channel
from app.schemas.models import TargetName
from app.services.live_state import get_live_state_service
from app.services.watch_channel import get_watch_channel
from app.services.websocket_hub import hub


def _merge_live_device_channels(devices: list[DeviceState]) -> list[DeviceState]:
    """Make the dashboard reflect a live companion connection immediately.

    Signal-derived device records intentionally age out when a device has not
    produced a feature recently. A phone or watch can still be connected and
    ready to receive a gentle intervention during that quiet interval, so the
    system dashboard also consults the authoritative device channels.
    """
    by_id = {device.device_id: device for device in devices}

    phone = get_phone_channel().state()
    if phone.device_id:
        existing = by_id.get(phone.device_id)
        by_id[phone.device_id] = DeviceState(
            device_id=phone.device_id,
            device_type=DeviceType.phone,
            connected=phone.connected,
            mode=existing.mode if existing else SourceMode.live,
            last_event_timestamp=phone.last_event_at or (existing.last_event_timestamp if existing else None),
        )

    watch = get_watch_channel().state()
    if watch.device_id:
        existing = by_id.get(watch.device_id)
        try:
            watch_mode = SourceMode(watch.source_mode)
        except ValueError:
            watch_mode = SourceMode.live
        by_id[watch.device_id] = DeviceState(
            device_id=watch.device_id,
            device_type=DeviceType.watch,
            connected=watch.connected,
            mode=existing.mode if existing else watch_mode,
            last_event_timestamp=watch.last_feature_at or (existing.last_event_timestamp if existing else None),
        )

    return list(by_id.values())


def build_system_status(session: Session) -> dict:
    live = get_live_state_service()

    db_ok = True
    try:
        session.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_ok = False

    active_models: dict[str, str | None] = {}
    for target in TargetName:
        model = registry.get_active_model(session, target.value)
        active_models[target.value] = model.model_id if model else None

    now = datetime.now(UTC)
    devices = _merge_live_device_channels(live.device_state_list())
    latest_signal_ts = max((d.last_event_timestamp for d in devices if d.last_event_timestamp), default=None)
    known_device_types = {"laptop", "phone", "rb3_vision", "arduino", "watch"}
    present_types = {d.device_type.value for d in devices if d.connected}
    missing_sensors = sorted(known_device_types - present_types)

    from app.simulation.engine import get_simulation_engine

    sim = get_simulation_engine()

    accelerated_status = (
        live.accelerated_backend.status(active_models)
        if live.accelerated_backend is not None
        else {"name": "accelerated_multi_target", "functional": False, "reason": "not configured"}
    )
    selected_status = (
        accelerated_status
        if live.selected_inference_provider == accelerated_status["name"]
        else live.inference_backend.status()
    )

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
            "available_providers": [live.inference_backend.status(), accelerated_status],
            "selected_provider": selected_status,
        },
        "generated_at": now,
    }
