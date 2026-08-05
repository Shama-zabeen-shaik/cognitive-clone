package com.cognitiveclone.phone.core.network

import com.cognitiveclone.phone.core.model.domain.ConnectionMode

/**
 * How to reach the laptop backend's device channel.
 *
 * - [ConnectionMode.USB_ADB] / [ConnectionMode.WIFI]: connect via WebSocket
 *   to [host]:[port][DEFAULT_PATH]. USB_ADB defaults to `127.0.0.1:8420`
 *   (requires `adb reverse tcp:8420 tcp:8420`); WIFI uses the laptop's
 *   actual LAN IP.
 * - [ConnectionMode.BLUETOOTH]: connect via Bluetooth Classic RFCOMM to the
 *   laptop's Bluetooth adapter identified by [bluetoothAddress] (MAC address,
 *   e.g. `"AA:BB:CC:DD:EE:FF"`). [host]/[port] are ignored in this mode.
 */
data class ConnectionProfile(
    val host: String = DEFAULT_HOST,
    val port: Int = DEFAULT_PORT,
    val mode: ConnectionMode = ConnectionMode.USB_ADB,
    /** MAC address of the laptop's Bluetooth adapter; only used when [mode] is BLUETOOTH. */
    val bluetoothAddress: String? = null,
) {
    val path: String get() = DEFAULT_PATH

    fun webSocketUrl(): String = "ws://$host:$port$path"

    fun restBaseUrl(): String = "http://$host:$port/"

    companion object {
        const val DEFAULT_HOST = "127.0.0.1"
        const val DEFAULT_PORT = 8420
        const val DEFAULT_PATH = "/api/v1/devices/phone/ws"
    }
}
