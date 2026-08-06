"""WRD6100 watch device-channel protocol — registration, feature events,
command dispatch/ack, and heartbeats exchanged over
WS /api/v1/devices/watch/ws (direct) or relayed through the phone channel.

Mirrors the phone protocol conventions (schemas/device_protocol.py) with
watch-specific extensions:
- WatchCapability / WatchCapabilityState — verified vs. unknown vs. simulated
- WatchFeatureEvent — derived body/activity features (never raw physiology)
- WatchInterventionCommand — recovery mode dispatch from backend → watch
- WatchCommandAck — status transitions from watch → backend
- WatchHeartbeat — queue-size and battery reporting

SCHEMA_VERSION bumps together with a new schemas/watch_*.schema.json revision.
No diagnosis, no medical claims. See docs/privacy-and-limitations.md.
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


class WatchCapabilityState(str, Enum):
    verified_available = "verified_available"
    verified_unavailable = "verified_unavailable"
    permission_denied = "permission_denied"
    temporarily_unavailable = "temporarily_unavailable"
    unsupported = "unsupported"
    unknown = "unknown"
    simulated = "simulated"


class WatchCapabilityName(str, Enum):
    accelerometer = "accelerometer"
    gyroscope = "gyroscope"
    step_activity = "step_activity"
    heart_rate = "heart_rate"
    skin_temperature = "skin_temperature"
    ambient_light = "ambient_light"
    wear_detection = "wear_detection"
    battery = "battery"
    haptic_actuator = "haptic_actuator"
    display_prompts = "display_prompts"
    button_feedback = "button_feedback"
    background_sampling = "background_sampling"
    phone_relay = "phone_relay"
    direct_wifi = "direct_wifi"


class WatchCapability(BaseModel):
    name: str
    state: WatchCapabilityState
    required_user_action: str | None = None
    notes: str | None = None


# ---------------------------------------------------------------------------
# Transport mode
# ---------------------------------------------------------------------------


class WatchTransportMode(str, Enum):
    mock = "mock"
    mobile_relay = "mobile_relay"
    direct_backend = "direct_backend"
    stub = "stub"


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------


class WatchRegistration(BaseModel):
    """First frame a watch (or relay) must send after opening the WS connection."""

    type: Literal["watch_register"] = "watch_register"
    schema_version: str = Field(default=SCHEMA_VERSION, alias="schemaVersion")
    device_id: str = Field(alias="deviceId")
    device_name: str = Field(alias="deviceName")
    firmware_version: str = Field(default="unknown", alias="firmwareVersion")
    transport_mode: WatchTransportMode = Field(alias="transportMode")
    pairing_token: str = Field(alias="pairingToken")
    capabilities: list[WatchCapability] = Field(default_factory=list)
    relay_device_id: str | None = Field(default=None, alias="relayDeviceId")

    model_config = {"populate_by_name": True}


class WatchRegistrationAck(BaseModel):
    type: Literal["watch_registration_ack"] = "watch_registration_ack"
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


class WatchFeatureEvent(BaseModel):
    """Derived body/activity feature frame — never raw physiology.

    All physiological values are derived features (trends, relative values,
    quality scores) rather than raw sensor readings. No diagnosis, no medical
    claims. See docs/privacy-and-limitations.md.
    """

    type: Literal["watch_feature"] = "watch_feature"
    schema_version: str = Field(default=SCHEMA_VERSION, alias="schemaVersion")
    event_id: str = Field(default_factory=lambda: str(uuid4()), alias="eventId")
    device_id: str = Field(alias="deviceId")
    session_id: str = Field(alias="sessionId")
    session_token: str = Field(alias="sessionToken")
    sequence_number: int = Field(alias="sequenceNumber")
    sample_timestamp: datetime = Field(alias="sampleTimestamp")
    relay_timestamp: datetime | None = Field(default=None, alias="relayTimestamp")
    transport_mode: WatchTransportMode = Field(alias="transportMode")

    # Motion features
    activity_level: float = Field(default=0.0, ge=0.0, le=1.0, alias="activityLevel")
    activity_confidence: float = Field(default=0.0, ge=0.0, le=1.0, alias="activityConfidence")
    motion_variability: float = Field(default=0.0, ge=0.0, le=1.0, alias="motionVariability")
    motion_intensity: float = Field(default=0.0, ge=0.0, le=1.0, alias="motionIntensity")
    stillness_duration_minutes: float = Field(default=0.0, ge=0.0, alias="stillnessDurationMinutes")
    movement_reset_detected: bool = Field(default=False, alias="movementResetDetected")

    # HR features (only when capability is verified_available or simulated)
    hr_trend: str = Field(default="unavailable", alias="hrTrend")
    hr_relative_to_baseline: float | None = Field(default=None, alias="hrRelativeToBaseline")
    hr_signal_quality: float = Field(default=0.0, ge=0.0, le=1.0, alias="hrSignalQuality")
    hr_algorithm: str | None = Field(default=None, alias="hrAlgorithm")
    hr_baseline_maturity: float = Field(default=0.0, ge=0.0, le=1.0, alias="hrBaselineMaturity")
    ppg_sample_coverage: float = Field(default=0.0, ge=0.0, le=1.0, alias="ppgSampleCoverage")
    hr_status: str = Field(default="unavailable", alias="hrStatus")

    # Skin temperature features (only when capability is verified_available or simulated)
    skin_temp_trend: str = Field(default="unavailable", alias="skinTempTrend")
    skin_temp_relative_to_baseline: float | None = Field(default=None, alias="skinTempRelativeToBaseline")
    skin_temp_signal_quality: float = Field(default=0.0, ge=0.0, le=1.0, alias="skinTempSignalQuality")

    # Device state
    battery_level: float | None = Field(default=None, ge=0.0, le=1.0, alias="batteryLevel")
    battery_charging: bool | None = Field(default=None, alias="batteryCharging")
    watch_worn: bool | None = Field(default=None, alias="watchWorn")

    # Data quality
    baseline_maturity: float = Field(default=0.0, ge=0.0, le=1.0, alias="baselineMaturity")
    sample_coverage: float = Field(default=0.0, ge=0.0, le=1.0, alias="sampleCoverage")
    signal_freshness_ms: int = Field(default=0, ge=0, alias="signalFreshnessMs")
    missingness_ratio: float = Field(default=0.0, ge=0.0, le=1.0, alias="missingnessRatio")
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0, alias="confidenceScore")

    # Intervention state
    intervention_active: bool = Field(default=False, alias="interventionActive")
    intervention_completed: bool = Field(default=False, alias="interventionCompleted")
    intervention_cancelled: bool = Field(default=False, alias="interventionCancelled")
    user_feedback: str | None = Field(default=None, alias="userFeedback")

    # Recovery observation
    recovery_motion_change: float | None = Field(default=None, alias="recoveryMotionChange")
    recovery_hr_trend_change: str | None = Field(default=None, alias="recoveryHrTrendChange")

    model_config = {"populate_by_name": True}


class WatchFeatureBatch(BaseModel):
    """Offline-queue flush: many feature events replayed after reconnection."""

    type: Literal["watch_feature_batch"] = "watch_feature_batch"
    events: list[WatchFeatureEvent]


# ---------------------------------------------------------------------------
# Heartbeat
# ---------------------------------------------------------------------------


class WatchHeartbeat(BaseModel):
    type: Literal["watch_heartbeat"] = "watch_heartbeat"
    device_id: str = Field(alias="deviceId")
    session_id: str = Field(alias="sessionId")
    session_token: str = Field(alias="sessionToken")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    queue_size: int = Field(default=0, alias="queueSize")
    battery_level: float | None = Field(default=None, alias="batteryLevel")

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# Intervention commands (backend → watch)
# ---------------------------------------------------------------------------


class WatchInterventionType(str, Enum):
    guided_breathing = "GUIDED_BREATHING"
    box_breathing = "BOX_BREATHING"
    movement_reset = "MOVEMENT_RESET"
    grounding_reset = "GROUNDING_RESET"
    quiet_check_in = "QUIET_CHECK_IN"
    recovery_complete = "RECOVERY_COMPLETE"
    manual_recovery = "MANUAL_RECOVERY"
    cancel = "CANCEL"


class BreathingPattern(BaseModel):
    inhale_seconds: float = 4.0
    hold_seconds: float = 0.0
    exhale_seconds: float = 6.0
    rest_seconds: float = 1.0
    cycles: int = 4
    allow_breath_hold: bool = False


class WatchInterventionCommand(BaseModel):
    type: Literal["watch_command"] = "watch_command"
    schema_version: str = Field(default=SCHEMA_VERSION, alias="schemaVersion")
    command_id: str = Field(default_factory=lambda: str(uuid4()), alias="commandId")
    target_device_id: str = Field(alias="targetDeviceId")
    intervention_type: WatchInterventionType = Field(alias="interventionType")
    issued_at: datetime = Field(default_factory=lambda: datetime.now(UTC), alias="issuedAt")
    expires_at: datetime | None = Field(default=None, alias="expiresAt")
    duration_seconds: int = Field(default=120, alias="durationSeconds")
    intensity: float = Field(default=0.5, ge=0.0, le=1.0)
    breathing_pattern: BreathingPattern | None = Field(default=None, alias="breathingPattern")
    reason_code: str = Field(default="", alias="reasonCode")
    correlation_id: str | None = Field(default=None, alias="correlationId")
    allow_snooze: bool = Field(default=True, alias="allowSnooze")
    allow_cancel: bool = Field(default=True, alias="allowCancel")
    source_mode: str = Field(default="simulated", alias="sourceMode")
    payload: dict[str, Any] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# Command acknowledgment (watch → backend)
# ---------------------------------------------------------------------------


class WatchCommandAckStatus(str, Enum):
    accepted = "ACCEPTED"
    started = "STARTED"
    completed = "COMPLETED"
    cancelled = "CANCELLED"
    failed = "FAILED"
    timed_out = "TIMED_OUT"
    snoozed = "SNOOZED"


class WatchCommandAck(BaseModel):
    type: Literal["watch_command_ack"] = "watch_command_ack"
    command_id: str = Field(alias="commandId")
    device_id: str = Field(alias="deviceId")
    session_id: str = Field(alias="sessionId")
    session_token: str = Field(alias="sessionToken")
    status: WatchCommandAckStatus
    detail: str | None = None
    user_feedback: str | None = Field(default=None, alias="userFeedback")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# Device state (for dashboard broadcast)
# ---------------------------------------------------------------------------


class WatchDeviceState(BaseModel):
    """GET /api/v1/devices/watch/state response."""

    connected: bool
    device_id: str | None = None
    session_id: str | None = None
    transport_mode: WatchTransportMode | None = None
    capabilities: list[WatchCapability] = Field(default_factory=list)
    last_heartbeat: datetime | None = None
    last_feature_at: datetime | None = None
    last_sequence_number: int | None = None
    queue_size_reported: int | None = None
    battery_level: float | None = None
    baseline_maturity: float | None = None
    source_mode: str = "simulated"


# ---------------------------------------------------------------------------
# Command dispatch request (dashboard → backend)
# ---------------------------------------------------------------------------


class WatchCommandDispatchRequest(BaseModel):
    intervention_type: WatchInterventionType = Field(alias="interventionType")
    target_device_id: str | None = Field(default=None, alias="targetDeviceId")
    duration_seconds: int = Field(default=120, alias="durationSeconds")
    intensity: float = Field(default=0.5, ge=0.0, le=1.0)
    breathing_pattern: BreathingPattern | None = Field(default=None, alias="breathingPattern")
    reason_code: str = Field(default="dashboard_manual", alias="reasonCode")
    allow_snooze: bool = Field(default=True, alias="allowSnooze")
    allow_cancel: bool = Field(default=True, alias="allowCancel")

    model_config = {"populate_by_name": True}


# ---------------------------------------------------------------------------
# Well-known pairing token for mock/relay connections
# ---------------------------------------------------------------------------

WATCH_MOCK_PAIRING_TOKEN = "watch-mock-trusted"
