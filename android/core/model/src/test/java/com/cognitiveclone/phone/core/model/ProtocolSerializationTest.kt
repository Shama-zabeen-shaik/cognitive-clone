package com.cognitiveclone.phone.core.model

import com.cognitiveclone.phone.core.model.domain.CapabilityState
import com.cognitiveclone.phone.core.model.domain.ConnectionMode
import com.cognitiveclone.phone.core.model.protocol.CommandAckFrame
import com.cognitiveclone.phone.core.model.protocol.CommandAckStatus
import com.cognitiveclone.phone.core.model.protocol.CommandFrame
import com.cognitiveclone.phone.core.model.protocol.CommandType
import com.cognitiveclone.phone.core.model.protocol.EventAckFrame
import com.cognitiveclone.phone.core.model.protocol.EventAckStatus
import com.cognitiveclone.phone.core.model.protocol.EventBatchFrame
import com.cognitiveclone.phone.core.model.protocol.EventFrame
import com.cognitiveclone.phone.core.model.protocol.EventPayload
import com.cognitiveclone.phone.core.model.protocol.HeartbeatFrame
import com.cognitiveclone.phone.core.model.protocol.InboundFrame
import com.cognitiveclone.phone.core.model.protocol.ProtocolCapability
import com.cognitiveclone.phone.core.model.protocol.ProtocolJson
import com.cognitiveclone.phone.core.model.protocol.RegisterFrame
import com.cognitiveclone.phone.core.model.protocol.RegistrationAckFrame
import com.cognitiveclone.phone.core.model.protocol.decodeInboundFrame
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Contract test against the exact JSON shape produced by
 * `app/schemas/device_protocol.py` (`model_dump_json(by_alias=True)`) and
 * the JSON Schema files under `schemas/android/`. Every field name below is
 * copied verbatim from those two sources — this is the single most
 * important test in this module because it is the only thing that
 * guarantees the Android client and the FastAPI backend agree on the wire
 * shape.
 */
class ProtocolSerializationTest {

    private fun parse(json: String): JsonObject = Json.parseToJsonElement(json).jsonObject

    // ---- register --------------------------------------------------------

    @Test
    fun `register frame serializes with exact camelCase field names`() {
        val frame = RegisterFrame(
            deviceId = "device-123",
            deviceName = "Pixel 9",
            manufacturer = "Google",
            model = "Pixel 9",
            androidVersion = "16",
            appVersion = "0.1.0",
            abi = "arm64-v8a",
            connectionMode = ConnectionMode.USB_ADB,
            pairingToken = "secret-token",
            capabilities = listOf(
                ProtocolCapability(
                    name = "activity_recognition",
                    state = CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE,
                    requiredUserAction = null,
                ),
            ),
        )

        val json = ProtocolJson.encodeToString(RegisterFrame.serializer(), frame)
        val obj = parse(json)

        assertEquals("register", obj["type"]?.jsonPrimitive?.content)
        assertEquals("1.0", obj["schemaVersion"]?.jsonPrimitive?.content)
        assertEquals("device-123", obj["deviceId"]?.jsonPrimitive?.content)
        assertEquals("Pixel 9", obj["deviceName"]?.jsonPrimitive?.content)
        assertEquals("Google", obj["manufacturer"]?.jsonPrimitive?.content)
        assertEquals("Pixel 9", obj["model"]?.jsonPrimitive?.content)
        assertEquals("16", obj["androidVersion"]?.jsonPrimitive?.content)
        assertEquals("0.1.0", obj["appVersion"]?.jsonPrimitive?.content)
        assertEquals("arm64-v8a", obj["abi"]?.jsonPrimitive?.content)
        assertEquals("usb_adb", obj["connectionMode"]?.jsonPrimitive?.content)
        assertEquals("secret-token", obj["pairingToken"]?.jsonPrimitive?.content)
        assertTrue(obj["capabilities"] is kotlinx.serialization.json.JsonArray)
    }

    @Test
    fun `register frame capabilities array uses snake_case required_user_action`() {
        val frame = RegisterFrame(
            deviceId = "d",
            deviceName = "n",
            manufacturer = "m",
            model = "m",
            androidVersion = "16",
            appVersion = "0.1.0",
            abi = "arm64-v8a",
            connectionMode = ConnectionMode.WIFI,
            pairingToken = "t",
            capabilities = listOf(
                ProtocolCapability("location", CapabilityState.PERMISSION_DENIED, "Grant location in Settings"),
            ),
        )
        val json = ProtocolJson.encodeToString(RegisterFrame.serializer(), frame)
        val capsArray = Json.parseToJsonElement(json).jsonObject["capabilities"]!!.let {
            it as kotlinx.serialization.json.JsonArray
        }
        val cap = capsArray[0].jsonObject
        assertEquals("location", cap["name"]?.jsonPrimitive?.content)
        assertEquals("permission_denied", cap["state"]?.jsonPrimitive?.content)
        assertEquals("Grant location in Settings", cap["required_user_action"]?.jsonPrimitive?.content)
    }

    @Test
    fun `register frame round trips`() {
        val original = RegisterFrame(
            deviceId = "device-123",
            deviceName = "Pixel 9",
            manufacturer = "Google",
            model = "Pixel 9",
            androidVersion = "16",
            appVersion = "0.1.0",
            abi = "arm64-v8a",
            connectionMode = ConnectionMode.WIFI,
            pairingToken = "secret-token",
            capabilities = emptyList(),
        )
        val json = ProtocolJson.encodeToString(RegisterFrame.serializer(), original)
        val decoded = ProtocolJson.decodeFromString(RegisterFrame.serializer(), json)
        assertEquals(original, decoded)
    }

    // ---- registration_ack -------------------------------------------------

    @Test
    fun `registration_ack decodes accepted response from server`() {
        val serverJson = """
            {"type":"registration_ack","accepted":true,"sessionId":"sess-1","sessionToken":"tok-1","serverTime":"2026-01-01T00:00:00Z","reason":null}
        """.trimIndent()
        val frame = ProtocolJson.decodeFromString(RegistrationAckFrame.serializer(), serverJson)
        assertTrue(frame.accepted)
        assertEquals("sess-1", frame.sessionId)
        assertEquals("tok-1", frame.sessionToken)
        assertEquals("2026-01-01T00:00:00Z", frame.serverTime)
        assertNull(frame.reason)
    }

    @Test
    fun `registration_ack decodes rejected response with reason`() {
        val serverJson = """
            {"type":"registration_ack","accepted":false,"sessionId":null,"sessionToken":null,"serverTime":"2026-01-01T00:00:00Z","reason":"invalid_pairing_token"}
        """.trimIndent()
        val frame = ProtocolJson.decodeFromString(RegistrationAckFrame.serializer(), serverJson)
        assertTrue(!frame.accepted)
        assertEquals("invalid_pairing_token", frame.reason)
    }

    @Test
    fun `decodeInboundFrame dispatches registration_ack by type discriminator`() {
        val serverJson = """{"type":"registration_ack","accepted":true,"sessionId":"s","sessionToken":"t","serverTime":"2026-01-01T00:00:00Z"}"""
        val inbound = decodeInboundFrame(serverJson)
        assertTrue(inbound is InboundFrame.RegistrationAck)
    }

    // ---- event / event_batch / event_ack -----------------------------------

    @Test
    fun `event frame serializes with exact field names and payload passthrough`() {
        val payload = EventPayload(
            signalType = "notification_load_score",
            value = 0.4,
            unit = null,
            quality = 1.0,
            extras = mapOf("app_package" to JsonPrimitive("com.example.chat")),
        ).toJsonObject()

        val frame = EventFrame(
            eventId = "11111111-1111-1111-1111-111111111111",
            eventType = "context.notification_load",
            timestamp = "2026-01-01T09:00:00Z",
            deviceId = "device-123",
            sessionId = "sess-1",
            sessionToken = "tok-1",
            sequenceNumber = 1,
            payload = payload,
        )

        val json = ProtocolJson.encodeToString(EventFrame.serializer(), frame)
        val obj = parse(json)

        assertEquals("event", obj["type"]?.jsonPrimitive?.content)
        assertEquals("1.0", obj["schemaVersion"]?.jsonPrimitive?.content)
        assertEquals("11111111-1111-1111-1111-111111111111", obj["eventId"]?.jsonPrimitive?.content)
        assertEquals("context.notification_load", obj["eventType"]?.jsonPrimitive?.content)
        assertEquals("2026-01-01T09:00:00Z", obj["timestamp"]?.jsonPrimitive?.content)
        assertEquals("device-123", obj["deviceId"]?.jsonPrimitive?.content)
        assertEquals("sess-1", obj["sessionId"]?.jsonPrimitive?.content)
        assertEquals("tok-1", obj["sessionToken"]?.jsonPrimitive?.content)
        assertEquals(1L, obj["sequenceNumber"]?.jsonPrimitive?.content?.toLong())
        assertEquals("android_phone", obj["source"]?.jsonPrimitive?.content)

        val payloadObj = obj["payload"]!!.jsonObject
        assertEquals("notification_load_score", payloadObj["signal_type"]?.jsonPrimitive?.content)
        assertEquals(0.4, payloadObj["value"]?.jsonPrimitive?.content?.toDouble())
        assertEquals("com.example.chat", payloadObj["app_package"]?.jsonPrimitive?.content)
    }

    @Test
    fun `event frame round trips through EventPayload helper`() {
        val original = EventFrame(
            eventId = "e-1",
            eventType = "checkin.submitted",
            timestamp = "2026-01-01T09:00:00Z",
            deviceId = "d",
            sessionId = "s",
            sessionToken = "t",
            sequenceNumber = 42,
            payload = EventPayload("mood_score", 0.8, "score", 0.9).toJsonObject(),
        )
        val json = ProtocolJson.encodeToString(EventFrame.serializer(), original)
        val decoded = ProtocolJson.decodeFromString(EventFrame.serializer(), json)
        assertEquals(original, decoded)

        val payload = EventPayload.fromJsonObject(decoded.payload)
        assertEquals("mood_score", payload.signalType)
        assertEquals(0.8, payload.value, 0.0001)
        assertEquals("score", payload.unit)
        assertEquals(0.9, payload.quality, 0.0001)
    }

    @Test
    fun `event_batch frame wraps events array`() {
        val e1 = EventFrame("event", "1.0", "e1", "t1", "ts1", "d", "s", "tok", 1)
        val e2 = EventFrame("event", "1.0", "e2", "t2", "ts2", "d", "s", "tok", 2)
        val batch = EventBatchFrame(events = listOf(e1, e2))

        val json = ProtocolJson.encodeToString(EventBatchFrame.serializer(), batch)
        val obj = parse(json)
        assertEquals("event_batch", obj["type"]?.jsonPrimitive?.content)
        val events = obj["events"]!!.let { it as kotlinx.serialization.json.JsonArray }
        assertEquals(2, events.size)
        assertEquals("e1", events[0].jsonObject["eventId"]?.jsonPrimitive?.content)

        val decoded = ProtocolJson.decodeFromString(EventBatchFrame.serializer(), json)
        assertEquals(batch, decoded)
    }

    @Test
    fun `event_ack decodes all three status values`() {
        for (status in EventAckStatus.entries) {
            val wire = when (status) {
                EventAckStatus.ACCEPTED -> "accepted"
                EventAckStatus.DUPLICATE -> "duplicate"
                EventAckStatus.REJECTED -> "rejected"
            }
            val json = """{"type":"event_ack","eventId":"e1","status":"$wire","reason":null}"""
            val frame = ProtocolJson.decodeFromString(EventAckFrame.serializer(), json)
            assertEquals(status, frame.status)
        }
    }

    @Test
    fun `decodeInboundFrame dispatches event_ack`() {
        val json = """{"type":"event_ack","eventId":"e1","status":"duplicate"}"""
        val inbound = decodeInboundFrame(json)
        assertTrue(inbound is InboundFrame.EventAck)
        assertEquals(EventAckStatus.DUPLICATE, (inbound as InboundFrame.EventAck).frame.status)
    }

    // ---- command / command_ack ---------------------------------------------

    @Test
    fun `command frame decodes from server with every commandType enum value`() {
        for (type in CommandType.entries) {
            val json = """
                {"type":"command","schemaVersion":"1.0","commandId":"c1","commandType":"${type.wireValue()}",
                 "timestamp":"2026-01-01T00:00:00Z","targetDeviceId":"d1","payload":{}}
            """.trimIndent()
            val frame = ProtocolJson.decodeFromString(CommandFrame.serializer(), json)
            assertEquals(type, frame.commandType)
            assertEquals("d1", frame.targetDeviceId)
        }
    }

    @Test
    fun `decodeInboundFrame dispatches command`() {
        val json = """{"type":"command","schemaVersion":"1.0","commandId":"c1","commandType":"PING","timestamp":"2026-01-01T00:00:00Z","targetDeviceId":"d1","payload":{}}"""
        val inbound = decodeInboundFrame(json)
        assertTrue(inbound is InboundFrame.Command)
        assertEquals(CommandType.PING, (inbound as InboundFrame.Command).frame.commandType)
    }

    @Test
    fun `command_ack frame serializes with exact field names for every status`() {
        for (status in CommandAckStatus.entries) {
            val frame = CommandAckFrame(commandId = "c1", status = status, detail = "ok")
            val json = ProtocolJson.encodeToString(CommandAckFrame.serializer(), frame)
            val obj = parse(json)
            assertEquals("command_ack", obj["type"]?.jsonPrimitive?.content)
            assertEquals("c1", obj["commandId"]?.jsonPrimitive?.content)
            assertEquals(status.wireValue(), obj["status"]?.jsonPrimitive?.content)
            assertEquals("ok", obj["detail"]?.jsonPrimitive?.content)
        }
    }

    // ---- heartbeat ----------------------------------------------------------

    @Test
    fun `heartbeat frame serializes with exact field names`() {
        val frame = HeartbeatFrame(
            deviceId = "d1",
            sessionId = "s1",
            sessionToken = "t1",
            timestamp = "2026-01-01T00:00:00Z",
            queueSize = 3,
        )
        val json = ProtocolJson.encodeToString(HeartbeatFrame.serializer(), frame)
        val obj = parse(json)
        assertEquals("heartbeat", obj["type"]?.jsonPrimitive?.content)
        assertEquals("d1", obj["deviceId"]?.jsonPrimitive?.content)
        assertEquals("s1", obj["sessionId"]?.jsonPrimitive?.content)
        assertEquals("t1", obj["sessionToken"]?.jsonPrimitive?.content)
        assertEquals(3, obj["queueSize"]?.jsonPrimitive?.content?.toInt())
    }

    private fun CommandType.wireValue(): String = name
    private fun CommandAckStatus.wireValue(): String = name
}
