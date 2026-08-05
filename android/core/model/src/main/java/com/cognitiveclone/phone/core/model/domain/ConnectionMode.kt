package com.cognitiveclone.phone.core.model.domain

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * How the phone is physically reaching the laptop backend. Mirrors
 * `ConnectionMode` in `app/schemas/device_protocol.py` field-for-field —
 * used both as a domain concept (ConnectionProfile) and directly inside the
 * wire `register` frame, so there is exactly one definition to keep in sync.
 */
@Serializable
enum class ConnectionMode {
    @SerialName("usb_adb")
    USB_ADB,

    @SerialName("wifi")
    WIFI,

    @SerialName("bluetooth")
    BLUETOOTH,
}
