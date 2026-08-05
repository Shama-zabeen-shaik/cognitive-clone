package com.cognitiveclone.phone.core.model.protocol

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

/** Server-pushed command. Mirrors `CommandEnvelope`. */
@Serializable
data class CommandFrame(
    val type: String = "command",
    val schemaVersion: String = "1.0",
    val commandId: String,
    val commandType: CommandType,
    val timestamp: String,
    val targetDeviceId: String,
    val payload: JsonObject = JsonObject(emptyMap()),
)

/** Client's response to a [CommandFrame]. Mirrors `CommandAckIn`. */
@Serializable
data class CommandAckFrame(
    val type: String = "command_ack",
    val commandId: String,
    val status: CommandAckStatus,
    val detail: String? = null,
)
