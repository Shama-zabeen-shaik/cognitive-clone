"""Watch data exporter — redacted diagnostics export.

Exports derived baseline metadata and diagnostics only.
Never exports raw physiological streams.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from .baseline import BaselineEngine
from .metrics import WatchMetrics
from .offline_queue import OfflineQueue


def export_diagnostics(
    baseline: BaselineEngine,
    metrics: WatchMetrics,
    queue: OfflineQueue,
    device_id: str,
    session_id: str | None = None,
) -> dict:
    """Export redacted diagnostics — aggregate values only, never raw signals."""
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "device_id": device_id,
        "session_id": session_id,
        "note": "Derived aggregate values only. No raw physiological data.",
        "baseline": baseline.export_metadata(),
        "metrics": metrics.summary(),
        "queue": queue.diagnostics(),
    }


def export_to_json(data: dict) -> str:
    return json.dumps(data, indent=2, default=str)
