"""Live signal event schema — the normalized envelope flowing over
POST /api/v1/signals/batch and WS /api/v1/live.

This is deliberately a superset of shared/schemas/sensor_event.schema.json
(device_id, timestamp, signal_type, value): it adds event_id, device_type,
unit, quality, source_mode, and metadata, and is the shape produced once a
raw per-device frame (see shared/schemas/*.json) has been normalized. See
docs/ml-workflow.md, "Dataset adapters and event normalization".
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class SourceMode(str, Enum):
    live = "live"
    recorded = "recorded"
    simulated = "simulated"


class DeviceType(str, Enum):
    laptop = "laptop"
    phone = "phone"
    rb3_vision = "rb3_vision"
    arduino = "arduino"
    watch = "watch"


class LiveSignalEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    device_id: str
    device_type: DeviceType
    timestamp: datetime
    signal_type: str
    value: float
    unit: str | None = None
    quality: float = Field(default=1.0, ge=0.0, le=1.0)
    source_mode: SourceMode = SourceMode.simulated
    metadata: dict[str, Any] = Field(default_factory=dict)


class SignalBatch(BaseModel):
    events: list[LiveSignalEvent]


class DeviceState(BaseModel):
    device_id: str
    device_type: DeviceType
    connected: bool
    mode: SourceMode
    last_event_timestamp: datetime | None = None
