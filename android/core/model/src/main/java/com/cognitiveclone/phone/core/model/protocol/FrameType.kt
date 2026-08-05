package com.cognitiveclone.phone.core.model.protocol

/** The `"type"` discriminator values used across every frame in the protocol. */
object FrameType {
    const val REGISTER = "register"
    const val REGISTRATION_ACK = "registration_ack"
    const val EVENT = "event"
    const val EVENT_BATCH = "event_batch"
    const val EVENT_ACK = "event_ack"
    const val COMMAND = "command"
    const val COMMAND_ACK = "command_ack"
    const val HEARTBEAT = "heartbeat"
}
