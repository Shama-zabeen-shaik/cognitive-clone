package com.cognitiveclone.phone.core.model.protocol

import kotlinx.serialization.Serializable

/** Client-sent keepalive. Mirrors `HeartbeatFrame` on the server. No ack is sent back. */
@Serializable
data class HeartbeatFrame(
    val type: String = "heartbeat",
    val deviceId: String,
    val sessionId: String,
    val sessionToken: String,
    val timestamp: String,
    val queueSize: Int = 0,
)
