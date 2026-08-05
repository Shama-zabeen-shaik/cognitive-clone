package com.cognitiveclone.phone.core.model.protocol

import kotlinx.serialization.Serializable

/**
 * Server's response to [RegisterFrame]. Mirrors `RegistrationAck` in
 * `app/schemas/device_protocol.py`. If [accepted] is false the server
 * closes the socket right after sending this and [reason] explains why
 * (e.g. "invalid_pairing_token").
 */
@Serializable
data class RegistrationAckFrame(
    val type: String = "registration_ack",
    val accepted: Boolean,
    val sessionId: String? = null,
    val sessionToken: String? = null,
    val serverTime: String? = null,
    val reason: String? = null,
)
