package com.cognitiveclone.phone.core.model.domain

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * Mirrors `DeviceCapabilityState` in `app/schemas/device_protocol.py`
 * exactly (same 7 values, same wire strings). Shared by the wire-protocol
 * `DeviceCapability` (sent on `register`) and the domain-layer
 * `CapabilityManager` (Module 13) so both speak the same vocabulary.
 */
@Serializable
enum class CapabilityState {
    @SerialName("unsupported")
    UNSUPPORTED,

    @SerialName("permission_denied")
    PERMISSION_DENIED,

    @SerialName("disabled")
    DISABLED,

    @SerialName("temporarily_unavailable")
    TEMPORARILY_UNAVAILABLE,

    @SerialName("failed")
    FAILED,

    @SerialName("operational")
    OPERATIONAL,

    @SerialName("not_yet_validated_on_physical_device")
    NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE,
}
