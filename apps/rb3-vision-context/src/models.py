"""Canonical RB3 domain models for the rb3-vision-context package.

Re-exports the protocol schemas from the backend for use by the mock
stream, feature extractor, transport, and CLI — so there is exactly one
definition of each frame type.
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

from app.schemas.rb3_protocol import (  # noqa: E402
    RB3_MOCK_PAIRING_TOKEN,
    SCHEMA_VERSION,
    Rb3Capability,
    Rb3CapabilityName,
    Rb3CapabilityState,
    Rb3CommandAck,
    Rb3CommandAckStatus,
    Rb3CommandDispatchRequest,
    Rb3ControlCommand,
    Rb3ControlType,
    Rb3DeviceState,
    Rb3FeatureBatch,
    Rb3FeatureEvent,
    Rb3Heartbeat,
    Rb3Registration,
    Rb3RegistrationAck,
    Rb3TransportMode,
)

__all__ = [
    "RB3_MOCK_PAIRING_TOKEN",
    "SCHEMA_VERSION",
    "Rb3Capability",
    "Rb3CapabilityName",
    "Rb3CapabilityState",
    "Rb3CommandAck",
    "Rb3CommandAckStatus",
    "Rb3CommandDispatchRequest",
    "Rb3ControlCommand",
    "Rb3ControlType",
    "Rb3DeviceState",
    "Rb3FeatureBatch",
    "Rb3FeatureEvent",
    "Rb3Heartbeat",
    "Rb3Registration",
    "Rb3RegistrationAck",
    "Rb3TransportMode",
]
