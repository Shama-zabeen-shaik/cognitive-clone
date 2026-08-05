"""Android phone device-channel protocol — registration, the semantic event
envelope, command dispatch/ack, and heartbeats exchanged over
WS /api/v1/devices/phone/ws.

This is a distinct, versioned envelope layer on top of the existing
LiveSignalEvent contract (app/schemas/events.py): a PhoneEventEnvelope's
payload is normalized into one or more LiveSignalEvent rows by
device_channel.py, so the phone becomes a drop-in event source for the same
ingest_events() pipeline the simulator already uses (see
docs/ml-workflow.md, "Dataset adapters and event normalization"). The
envelope layer exists on top of that because, unlike the simulator, a real
phone needs delivery guarantees LiveSignalEvent alone doesn't carry:
eventId-based dedup, sequenceNumber ordering, and command/ack round trips.

Canonical JSON Schema for this envelope lives in schemas/android/ — keep
both in sync when changing shape; SCHEMA_VERSION bumps together with a new
schemas/android/*.schema.json revision.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Annotated, Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

SCHEMA_VERSION = "1.0"


class CommandType(str, Enum):
    show_nudge = "SHOW_NUDGE"
    start_breathing = "START_BREATHING"
    start_focus_mode = "START_FOCUS_MODE"
    start_recovery_mode = "START_RECOVERY_MODE"
    request_checkin = "REQUEST_CHECKIN"
    vibrate_pattern = "VIBRATE_PATTERN"
    open_cognitive_timeline = "OPEN_COGNITIVE_TIMELINE"
    cancel_intervention = "CANCEL_INTERVENTION"
    update_configuration = "UPDATE_CONFIGURATION"
    ping = "PING"


class CommandAckStatus(str, Enum):
    accepted = "ACCEPTED"
    rejected = "REJECTED"
    started = "STARTED"
    completed = "COMPLETED"
    cancelled = "CANCELLED"
    failed = "FAILED"
    timed_out = "TIMED_OUT"


class ConnectionMode(str, Enum):
    usb_adb = "usb_adb"
    wifi = "wifi"
    bluetooth = "bluetooth"


class DeviceCapabilityState(str, Enum):
    unsupported = "unsupported"
    permission_denied = "permission_denied"
    disabled = "disabled"
    temporarily_unavailable = "temporarily_unavailable"
    failed = "failed"
    operational = "operational"
    not_yet_validated = "not_yet_validated_on_physical_device"


class DeviceCapability(BaseModel):
    name: str
    state: DeviceCapabilityState
    required_user_action: str | None = None


class PhoneRegistration(BaseModel):
    """First frame a phone must send after opening the WS connection."""

    type: Literal["register"] = "register"
    schema_version: str = Field(default=SCHEMA_VERSION, alias="schemaVersion")
    device_id: str = Field(alias="deviceId")
    device_name: str = Field(alias="deviceName")
    manufacturer: str
    model: str
    android_version: str = Field(alias="androidVersion")
    app_version: str = Field(alias="appVersion")
    abi: str
    connection_mode: ConnectionMode = Field(alias="connectionMode")
    pairing_token: str = Field(alias="pairingToken")
    capabilities: list[DeviceCapability] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class RegistrationAck(BaseModel):
    type: Literal["registration_ack"] = "registration_ack"
    accepted: bool
    session_id: str | None = Field(default=None, alias="sessionId")
    session_token: str | None = Field(default=None, alias="sessionToken")
    server_time: datetime = Field(default_factory=lambda: datetime.utcnow(), alias="serverTime")
    reason: str | None = None

    model_config = {"populate_by_name": True}


class PhoneEventEnvelope(BaseModel):
    type: Literal["event"] = "event"
    schema_version: str = Field(default=SCHEMA_VERSION, alias="schemaVersion")
    event_id: str = Field(default_factory=lambda: str(uuid4()), alias="eventId")
    event_type: str = Field(alias="eventType")
    timestamp: datetime
    device_id: str = Field(alias="deviceId")
    session_id: str = Field(alias="sessionId")
    session_token: str = Field(alias="sessionToken")
    sequence_number: int = Field(alias="sequenceNumber")
    source: Literal["android_phone"] = "android_phone"
    payload: dict[str, Any] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


class PhoneEventBatch(BaseModel):
    """Offline-queue flush: many envelopes replayed after reconnection."""

    type: Literal["event_batch"] = "event_batch"
    events: list[PhoneEventEnvelope]


class EventAck(BaseModel):
    type: Literal["event_ack"] = "event_ack"
    event_id: str = Field(alias="eventId")
    status: Literal["accepted", "duplicate", "rejected"]
    reason: str | None = None

    model_config = {"populate_by_name": True}


class CommandEnvelope(BaseModel):
    type: Literal["command"] = "command"
    schema_version: str = Field(default=SCHEMA_VERSION, alias="schemaVersion")
    command_id: str = Field(default_factory=lambda: str(uuid4()), alias="commandId")
    command_type: CommandType = Field(alias="commandType")
    timestamp: datetime = Field(default_factory=lambda: datetime.utcnow())
    target_device_id: str = Field(alias="targetDeviceId")
    payload: dict[str, Any] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


class CommandDispatchRequest(BaseModel):
    """Body for POST /api/v1/devices/phone/commands (dashboard dev controls)."""

    command_type: CommandType = Field(alias="commandType")
    target_device_id: str | None = Field(default=None, alias="targetDeviceId")
    payload: dict[str, Any] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


class CommandAckIn(BaseModel):
    type: Literal["command_ack"] = "command_ack"
    command_id: str = Field(alias="commandId")
    status: CommandAckStatus
    detail: str | None = None

    model_config = {"populate_by_name": True}


class HeartbeatFrame(BaseModel):
    type: Literal["heartbeat"] = "heartbeat"
    device_id: str = Field(alias="deviceId")
    session_id: str = Field(alias="sessionId")
    session_token: str = Field(alias="sessionToken")
    timestamp: datetime = Field(default_factory=lambda: datetime.utcnow())
    queue_size: int = Field(default=0, alias="queueSize")

    model_config = {"populate_by_name": True}


InboundFrame = Annotated[
    PhoneRegistration | PhoneEventEnvelope | PhoneEventBatch | CommandAckIn | HeartbeatFrame,
    Field(discriminator="type"),
]


class PhoneCommandStatus(BaseModel):
    """GET /api/v1/devices/phone/commands/{command_id} response."""

    command_id: str
    command_type: CommandType
    status: CommandAckStatus | Literal["pending", "not_delivered"]
    detail: str | None = None
    dispatched_at: datetime | None = None
    acked_at: datetime | None = None


class PhoneDeviceState(BaseModel):
    """GET /api/v1/devices/phone/state response — diagnostics screen source."""

    connected: bool
    device_id: str | None = None
    session_id: str | None = None
    connection_mode: ConnectionMode | None = None
    last_heartbeat: datetime | None = None
    last_event_at: datetime | None = None
    last_sequence_number: int | None = None
    queue_size_reported: int | None = None
    capabilities: list[DeviceCapability] = Field(default_factory=list)
