package com.cognitiveclone.phone.core.model.protocol

import kotlinx.serialization.json.Json

/**
 * Single shared [Json] instance for encoding/decoding every frame in the
 * device-channel wire protocol (WS /api/v1/devices/phone/ws).
 *
 * `encodeDefaults = true` is required: every frame's `type` discriminator
 * (and `schemaVersion`/`source` on some frames) is modeled as a Kotlin
 * property with a default value so callers don't have to repeat it, but the
 * server-side Pydantic models require that field to be *present* on the
 * wire — kotlinx.serialization omits default-valued properties unless this
 * flag is set.
 *
 * `ignoreUnknownKeys = true` so a server that adds a new optional field
 * later doesn't break older clients.
 */
val ProtocolJson: Json = Json {
    encodeDefaults = true
    ignoreUnknownKeys = true
    explicitNulls = true
    isLenient = false
}
