package com.cognitiveclone.phone.core.model.protocol

import com.cognitiveclone.phone.core.model.domain.CapabilityState
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * Wire shape of one entry in `register.capabilities`. Field names match
 * `DeviceCapability` in `app/schemas/device_protocol.py` — note the server
 * model uses `required_user_action` (snake_case, no camelCase alias), unlike
 * every other field in this protocol, so this is the one frame member that
 * needs an explicit [SerialName].
 */
@Serializable
data class ProtocolCapability(
    val name: String,
    val state: CapabilityState,
    @SerialName("required_user_action") val requiredUserAction: String? = null,
)
