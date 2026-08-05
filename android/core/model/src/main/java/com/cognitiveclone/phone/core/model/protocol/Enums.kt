package com.cognitiveclone.phone.core.model.protocol

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Mirrors `CommandType` in `app/schemas/device_protocol.py` exactly. */
@Serializable
enum class CommandType {
    @SerialName("SHOW_NUDGE") SHOW_NUDGE,
    @SerialName("START_BREATHING") START_BREATHING,
    @SerialName("START_FOCUS_MODE") START_FOCUS_MODE,
    @SerialName("START_RECOVERY_MODE") START_RECOVERY_MODE,
    @SerialName("REQUEST_CHECKIN") REQUEST_CHECKIN,
    @SerialName("VIBRATE_PATTERN") VIBRATE_PATTERN,
    @SerialName("OPEN_COGNITIVE_TIMELINE") OPEN_COGNITIVE_TIMELINE,
    @SerialName("CANCEL_INTERVENTION") CANCEL_INTERVENTION,
    @SerialName("UPDATE_CONFIGURATION") UPDATE_CONFIGURATION,
    @SerialName("PING") PING,
}

/** Mirrors `CommandAckStatus` in `app/schemas/device_protocol.py` exactly. */
@Serializable
enum class CommandAckStatus {
    @SerialName("ACCEPTED") ACCEPTED,
    @SerialName("REJECTED") REJECTED,
    @SerialName("STARTED") STARTED,
    @SerialName("COMPLETED") COMPLETED,
    @SerialName("CANCELLED") CANCELLED,
    @SerialName("FAILED") FAILED,
    @SerialName("TIMED_OUT") TIMED_OUT,
}

/** Mirrors `EventAck.status` (a `Literal`, not a Python enum) on the server. */
@Serializable
enum class EventAckStatus {
    @SerialName("accepted") ACCEPTED,
    @SerialName("duplicate") DUPLICATE,
    @SerialName("rejected") REJECTED,
}
