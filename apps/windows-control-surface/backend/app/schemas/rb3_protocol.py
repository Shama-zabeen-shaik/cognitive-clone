"""RB3 Gen 2 Vision Kit device-channel protocol — registration, derived
environmental-context feature events, control-command dispatch/ack, and
heartbeats exchanged over WS /api/v1/devices/rb3/ws.

Mirrors the watch protocol conventions (schemas/watch_protocol.py) with
RB3-specific extensions:
- Rb3CapabilityState / Rb3CapabilityName — verified vs. unknown vs. simulated
- Rb3FeatureEvent — derived, non-identifying environmental/posture features
  (never raw video, never face identity, never biometrics)
- Rb3ControlCommand — software-only privacy/control commands dispatched
  from backend -> RB3 device (pause/resume capture, recalibrate baseline).
  There is no physical actuator on the RB3 Vision Kit in this repository,
  so there is no haptic/display/buzzer command type here (contrast with
  the watch's WatchInterventionCommand) — inventing one would violate the
  "no undocumented hardware capability" constraint.
- Rb3CommandAck — status transitions from RB3 device -> backend

SCHEMA_VERSION bumps together with a new schemas/rb3_*.schema.json revision.

PRIVACY: no face recognition, no raw video/image storage or transmission,
no biometric identification, no employee-surveillance framing, no emotion/
mood inference, no productivity scoring. See docs/privacy-and-limitations.md
and apps/rb3-vision-context/docs/privacy-model.md.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

SCHEMA_VERSION = "1.0"

# ---------------------------------------------------------------------------
# Capability model
# ---------------------------------------------------------------------------


class Rb3CapabilityState(str, Enum):
    verified_available = "verified_available"
    verified_unavailable = "verified_unavailable"
    permission_denied = "permission_denied"
    temporarily_unavailable = "temporarily_unavailable"
    unsupported = "unsupported"
    unknown = "unknown"
    simulated = "simulated"


class Rb3CapabilityName(str, Enum):
    camera_frame_capture = "camera_frame_capture"
    ambient_light_estimation = "ambient_light_estimation"
    motion_load_estimation = "motion_load_estimation"
    presence_detection = "presence_detection"
    posture_proxy_estimation = "posture_proxy_estimation"
    npu_inference = "npu_inference"
    background_capture = "background_capture"
    direct_wifi = "direct_wifi"
    on_device_frame_discard = "on_device_frame_discard"


class Rb3Capability(BaseModel):
    name: str
    state: Rb3CapabilityState
    required_user_action: str | None = None
    notes: str | None = None


# ---------------------------------------------------------------------------
# Transport mode
# ---------------------------------------------------------------------------


class Rb3TransportMode(str, Enum):
    mock = "mock"
    direct_backend = "direct_backend"
    stub = "stub"


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------


class Rb3Registration(BaseModel):
    """First frame an RB3 device (or the mock stream) must send after
    opening the WS connection."""

    type: Literal["rb3_register"] = "rb3_register"
    schema_version: str = Field(default=SCHEMA_VERSION, alias="schemaVersion")
    device_id: str = Field(alias="deviceId")
    device_name: str = Field(alias="deviceName")
    firmware_version: str = Field(default="unknown", alias="firmwareVersion")
    transport_mode: Rb3TransportMode = Field(alias="transportMode")
    pairing_token: str = Field(alias="pairingToken")
    capabilities: list[Rb3Capability] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class Rb3RegistrationAck(BaseModel):
    type: Literal["rb3_registration_ack"] = "rb3_registration_ack"
    accepted: bool
    session_id: str | None = Field(default=None, alias="sessionId")
    session_token: str | None = Field(default=None, alias="sessionToken")
    server_time: datetime = Field(
        default_factory=lambda: datetime.now(UTC), alias="serverTime"
    )
    reason: str | None = None

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# Feature events
# ---------------------------------------------------------------------------


class Rb3FeatureEvent(BaseModel):
    """Derived, non-identifying environmental-context feature frame.

    Every field here is a *derived* value computed on-device (or, in mock
    mode, synthesized directly in the shape a real derivation would
    produce). The raw camera frame that would inform these values is never
    included, stored, or transmitted — see
    apps/rb3-vision-context/docs/privacy-model.md, "capture -> derive ->
    discard" loop. No face recognition, no biometrics, no raw video, no
    diagnosis, no medical claims, no productivity or emotion scoring.
    """

    type: Literal["rb3_feature"] = "rb3_feature"
    schema_version: str = Field(default=SCHEMA_VERSION, alias="schemaVersion")
    event_id: str = Field(default_factory=lambda: str(uuid4()), alias="eventId")
    device_id: str = Field(alias="deviceId")
    session_id: str = Field(alias="sessionId")
    session_token: str = Field(alias="sessionToken")
    sequence_number: int = Field(alias="sequenceNumber")
    sample_timestamp: datetime = Field(alias="sampleTimestamp")
    transport_mode: Rb3TransportMode = Field(alias="transportMode")

    # Raw-ish environmental signals (shared/schemas/rb3_context_frame.schema.json)
    ambient_lux: float = Field(default=0.0, ge=0.0, alias="ambientLux")
    ambient_brightness: float | None = Field(
        default=None, ge=0.0, le=1.0, alias="ambientBrightness"
    )
    motion_load: float = Field(default=0.0, ge=0.0, le=1.0, alias="motionLoad")
    presence_detected: bool = Field(default=False, alias="presenceDetected")
    person_count: int = Field(default=0, ge=0, le=20, alias="personCount")
    other_people_count: int = Field(default=0, ge=0, le=19, alias="otherPeopleCount")
    person_count_confidence: float = Field(
        default=0.0, ge=0.0, le=1.0, alias="personCountConfidence"
    )
    sound_level_dbfs: float | None = Field(
        default=None, ge=-120.0, le=0.0, alias="soundLevelDbfs"
    )
    sound_available: bool = Field(default=False, alias="soundAvailable")
    sound_state: int = Field(default=0, ge=-1, le=1, alias="soundState")
    ambient_light_state: int = Field(default=0, ge=-1, le=1, alias="ambientLightState")
    sudden_movement_detected: bool = Field(
        default=False, alias="suddenMovementDetected"
    )
    posture_state: int = Field(default=0, ge=0, le=2, alias="postureState")
    same_state_duration_seconds: float = Field(
        default=0.0, ge=0.0, alias="sameStateDurationSeconds"
    )
    prolonged_state_detected: bool = Field(
        default=False, alias="prolongedStateDetected"
    )

    # Windowed derived features (configs/feature_schema.v1.yaml "vision" group)
    person_present_ratio: float = Field(default=0.0, ge=0.0, le=1.0, alias="personPresentRatio")
    slouch_score_mean: float = Field(default=0.0, ge=0.0, le=1.0, alias="slouchScoreMean")
    head_forward_score_mean: float = Field(default=0.0, ge=0.0, le=1.0, alias="headForwardScoreMean")
    posture_variability: float = Field(default=0.0, ge=0.0, le=1.0, alias="postureVariability")
    restlessness_score: float = Field(default=0.0, ge=0.0, le=1.0, alias="restlessnessScore")
    away_from_desk_ratio: float = Field(default=0.0, ge=0.0, le=1.0, alias="awayFromDeskRatio")

    # Data quality
    baseline_maturity: float = Field(default=0.0, ge=0.0, le=1.0, alias="baselineMaturity")
    sample_coverage: float = Field(default=0.0, ge=0.0, le=1.0, alias="sampleCoverage")
    signal_freshness_ms: int = Field(default=0, ge=0, alias="signalFreshnessMs")
    missingness_ratio: float = Field(default=0.0, ge=0.0, le=1.0, alias="missingnessRatio")
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0, alias="confidenceScore")

    # Capture-pipeline attestation — never a frame, only a record that a
    # frame was captured-and-immediately-discarded on-device (or, in mock
    # mode, that the discard step of the pipeline ran).
    frame_captured: bool = Field(default=False, alias="frameCaptured")
    frame_discarded: bool = Field(default=False, alias="frameDiscarded")
    lens_obstructed: bool = Field(default=False, alias="lensObstructed")

    # Capture-pause state (privacy control)
    capture_paused: bool = Field(default=False, alias="capturePaused")

    model_config = {"populate_by_name": True}


class Rb3FeatureBatch(BaseModel):
    """Offline-queue flush: many feature events replayed after reconnection."""

    type: Literal["rb3_feature_batch"] = "rb3_feature_batch"
    events: list[Rb3FeatureEvent]


# ---------------------------------------------------------------------------
# Heartbeat
# ---------------------------------------------------------------------------


class Rb3Heartbeat(BaseModel):
    type: Literal["rb3_heartbeat"] = "rb3_heartbeat"
    device_id: str = Field(alias="deviceId")
    session_id: str = Field(alias="sessionId")
    session_token: str = Field(alias="sessionToken")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    queue_size: int = Field(default=0, alias="queueSize")
    capture_paused: bool = Field(default=False, alias="capturePaused")

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# Control commands (backend -> RB3) — software-only, no invented hardware
# ---------------------------------------------------------------------------


class Rb3ControlType(str, Enum):
    pause_capture = "PAUSE_CAPTURE"
    resume_capture = "RESUME_CAPTURE"
    recalibrate_baseline = "RECALIBRATE_BASELINE"
    cancel = "CANCEL"


class Rb3ControlCommand(BaseModel):
    type: Literal["rb3_command"] = "rb3_command"
    schema_version: str = Field(default=SCHEMA_VERSION, alias="schemaVersion")
    command_id: str = Field(default_factory=lambda: str(uuid4()), alias="commandId")
    target_device_id: str = Field(alias="targetDeviceId")
    control_type: Rb3ControlType = Field(alias="controlType")
    issued_at: datetime = Field(default_factory=lambda: datetime.now(UTC), alias="issuedAt")
    expires_at: datetime | None = Field(default=None, alias="expiresAt")
    reason_code: str = Field(default="", alias="reasonCode")
    correlation_id: str | None = Field(default=None, alias="correlationId")
    source_mode: str = Field(default="simulated", alias="sourceMode")
    payload: dict[str, Any] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# Command acknowledgment (RB3 -> backend)
# ---------------------------------------------------------------------------


class Rb3CommandAckStatus(str, Enum):
    accepted = "ACCEPTED"
    started = "STARTED"
    completed = "COMPLETED"
    cancelled = "CANCELLED"
    failed = "FAILED"
    timed_out = "TIMED_OUT"


class Rb3CommandAck(BaseModel):
    type: Literal["rb3_command_ack"] = "rb3_command_ack"
    command_id: str = Field(alias="commandId")
    device_id: str = Field(alias="deviceId")
    session_id: str = Field(alias="sessionId")
    session_token: str = Field(alias="sessionToken")
    status: Rb3CommandAckStatus
    detail: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# Device state (for dashboard broadcast)
# ---------------------------------------------------------------------------


class Rb3DeviceState(BaseModel):
    """GET /api/v1/devices/rb3/state response."""

    connected: bool
    device_id: str | None = None
    session_id: str | None = None
    transport_mode: Rb3TransportMode | None = None
    capabilities: list[Rb3Capability] = Field(default_factory=list)
    last_heartbeat: datetime | None = None
    last_feature_at: datetime | None = None
    last_sequence_number: int | None = None
    queue_size_reported: int | None = None
    capture_paused: bool = False
    baseline_maturity: float | None = None
    source_mode: str = "simulated"


# ---------------------------------------------------------------------------
# Command dispatch request (dashboard -> backend)
# ---------------------------------------------------------------------------


class Rb3CommandDispatchRequest(BaseModel):
    control_type: Rb3ControlType = Field(alias="controlType")
    target_device_id: str | None = Field(default=None, alias="targetDeviceId")
    reason_code: str = Field(default="dashboard_manual", alias="reasonCode")

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# Well-known pairing token for mock connections
# ---------------------------------------------------------------------------

RB3_MOCK_PAIRING_TOKEN = "rb3-mock-trusted"
