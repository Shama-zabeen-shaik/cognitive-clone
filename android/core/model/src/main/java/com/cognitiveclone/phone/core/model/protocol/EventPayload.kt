package com.cognitiveclone.phone.core.model.protocol

import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put

/**
 * Convenience wrapper over an [EventFrame.payload] `JsonObject`: the four
 * well-known keys (`signal_type`/`value`/`unit`/`quality`) the server maps
 * 1:1 onto `LiveSignalEvent`, plus arbitrary opaque extra fields that flow
 * through untouched as metadata.
 */
data class EventPayload(
    val signalType: String,
    val value: Double,
    val unit: String? = null,
    val quality: Double = 1.0,
    val extras: Map<String, JsonElement> = emptyMap(),
) {
    fun toJsonObject(): JsonObject = buildJsonObject {
        put("signal_type", JsonPrimitive(signalType))
        put("value", JsonPrimitive(value))
        put("unit", unit?.let { JsonPrimitive(it) } ?: JsonNull)
        put("quality", JsonPrimitive(quality))
        extras.forEach { (key, element) -> put(key, element) }
    }

    companion object {
        private const val SIGNAL_TYPE = "signal_type"
        private const val VALUE = "value"
        private const val UNIT = "unit"
        private const val QUALITY = "quality"
        private val KNOWN_KEYS = setOf(SIGNAL_TYPE, VALUE, UNIT, QUALITY)

        fun fromJsonObject(payload: JsonObject): EventPayload {
            val signalType = payload[SIGNAL_TYPE]?.jsonPrimitive?.content.orEmpty()
            val value = payload[VALUE]?.jsonPrimitive?.content?.toDoubleOrNull() ?: 0.0
            val unit = payload[UNIT]?.let { if (it is JsonNull) null else it.jsonPrimitive.content }
            val quality = payload[QUALITY]?.jsonPrimitive?.content?.toDoubleOrNull() ?: 1.0
            val extras = payload.filterKeys { it !in KNOWN_KEYS }
            return EventPayload(signalType, value, unit, quality, extras)
        }
    }
}
