"""Canonical watch domain models for the watch-ingestion package.

Re-exports the protocol schemas from the backend for use by the mock stream,
feature extractor, transport, and CLI — so there is exactly one definition
of each frame type. Also defines watch-ingestion-specific types that don't
belong in the backend schema layer.
"""

from __future__ import annotations

# Re-export backend protocol types so the rest of the package imports from here.
from sys import path as _sys_path
import os as _os

# Allow importing from the backend when running from the repo root.
_backend_root = _os.path.join(
    _os.path.dirname(__file__), "..", "..", "windows-control-surface", "backend"
)
if _backend_root not in _sys_path:
    _sys_path.insert(0, _backend_root)

from app.schemas.watch_protocol import (  # noqa: E402
    BreathingPattern,
    SCHEMA_VERSION,
    WATCH_MOCK_PAIRING_TOKEN,
    WatchCapability,
    WatchCapabilityName,
    WatchCapabilityState,
    WatchCommandAck,
    WatchCommandAckStatus,
    WatchCommandDispatchRequest,
    WatchDeviceState,
    WatchFeatureBatch,
    WatchFeatureEvent,
    WatchHeartbeat,
    WatchInterventionCommand,
    WatchInterventionType,
    WatchRegistration,
    WatchRegistrationAck,
    WatchTransportMode,
)

__all__ = [
    "BreathingPattern",
    "SCHEMA_VERSION",
    "WATCH_MOCK_PAIRING_TOKEN",
    "WatchCapability",
    "WatchCapabilityName",
    "WatchCapabilityState",
    "WatchCommandAck",
    "WatchCommandAckStatus",
    "WatchCommandDispatchRequest",
    "WatchDeviceState",
    "WatchFeatureBatch",
    "WatchFeatureEvent",
    "WatchHeartbeat",
    "WatchInterventionCommand",
    "WatchInterventionType",
    "WatchRegistration",
    "WatchRegistrationAck",
    "WatchTransportMode",
]
