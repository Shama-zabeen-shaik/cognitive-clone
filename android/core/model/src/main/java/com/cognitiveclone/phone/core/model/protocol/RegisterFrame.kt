package com.cognitiveclone.phone.core.model.protocol

import com.cognitiveclone.phone.core.model.domain.ConnectionMode
import kotlinx.serialization.Serializable

/**
 * First frame the client must send after opening the WebSocket. Field-for
 * field match with `PhoneRegistration` in `app/schemas/device_protocol.py`
 * / `schemas/android/registration.schema.json`.
 */
@Serializable
data class RegisterFrame(
    val type: String = "register",
    val schemaVersion: String = "1.0",
    val deviceId: String,
    val deviceName: String,
    val manufacturer: String,
    val model: String,
    val androidVersion: String,
    val appVersion: String,
    val abi: String,
    val connectionMode: ConnectionMode,
    val pairingToken: String,
    val capabilities: List<ProtocolCapability> = emptyList(),
)
