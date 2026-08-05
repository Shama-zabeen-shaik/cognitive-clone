package com.cognitiveclone.phone.core.model.protocol

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

/**
 * A semantic event sent after registration. Mirrors `PhoneEventEnvelope` in
 * `app/schemas/device_protocol.py` / `schemas/android/event-envelope.schema.json`.
 *
 * [payload] is kept as a raw [JsonObject] rather than a fixed data class:
 * the server only interprets `signal_type`/`value`/`unit`/`quality` out of
 * it and preserves everything else verbatim as `LiveSignalEvent.metadata`
 * (see device_channel.py `_to_live_signal_event`), so the client must be
 * able to attach arbitrary extra event-specific fields too. Use
 * [EventPayload.toJsonObject] to build one from the well-known fields plus
 * extras.
 */
@Serializable
data class EventFrame(
    val type: String = "event",
    val schemaVersion: String = "1.0",
    val eventId: String,
    val eventType: String,
    val timestamp: String,
    val deviceId: String,
    val sessionId: String,
    val sessionToken: String,
    val sequenceNumber: Long,
    val source: String = "android_phone",
    val payload: JsonObject = JsonObject(emptyMap()),
)

/** `{"type":"event_batch","events":[...]}` — offline-queue replay after reconnect. */
@Serializable
data class EventBatchFrame(
    val type: String = "event_batch",
    val events: List<EventFrame>,
)

/** Server's per-event acknowledgement. Mirrors `EventAck`. */
@Serializable
data class EventAckFrame(
    val type: String = "event_ack",
    val eventId: String,
    val status: EventAckStatus,
    val reason: String? = null,
)
