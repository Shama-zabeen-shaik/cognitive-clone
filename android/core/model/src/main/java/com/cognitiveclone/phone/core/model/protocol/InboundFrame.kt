package com.cognitiveclone.phone.core.model.protocol

import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonPrimitive

/** Sealed wrapper over every frame type the client can receive from the server. */
sealed interface InboundFrame {
    data class RegistrationAck(val frame: RegistrationAckFrame) : InboundFrame
    data class EventAck(val frame: EventAckFrame) : InboundFrame
    data class Command(val frame: CommandFrame) : InboundFrame
    data class Unknown(val type: String?, val raw: String) : InboundFrame
}

/**
 * Inspects the `"type"` discriminator of a raw server frame and decodes it
 * into the matching typed frame. Mirrors the `frame_type` dispatch in
 * `app/api/devices.py::phone_ws` (but on the receiving side of the client).
 */
fun decodeInboundFrame(raw: String): InboundFrame {
    val element = ProtocolJson.parseToJsonElement(raw)
    val type = (element as? JsonObject)?.get("type")?.jsonPrimitive?.content
    return when (type) {
        FrameType.REGISTRATION_ACK -> InboundFrame.RegistrationAck(ProtocolJson.decodeFromJsonElement(RegistrationAckFrame.serializer(), element))
        FrameType.EVENT_ACK -> InboundFrame.EventAck(ProtocolJson.decodeFromJsonElement(EventAckFrame.serializer(), element))
        FrameType.COMMAND -> InboundFrame.Command(ProtocolJson.decodeFromJsonElement(CommandFrame.serializer(), element))
        else -> InboundFrame.Unknown(type, raw)
    }
}
