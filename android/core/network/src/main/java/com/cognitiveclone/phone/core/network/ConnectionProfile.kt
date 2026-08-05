package com.cognitiveclone.phone.core.network

import com.cognitiveclone.phone.core.model.domain.ConnectionMode

/**
 * How to reach the laptop backend's device channel. Defaults match the
 * USB/ADB-reverse quickstart in the spec: `adb reverse tcp:8420 tcp:8420`
 * then talk to `127.0.0.1:8420` as if the backend were local.
 */
data class ConnectionProfile(
    val host: String = DEFAULT_HOST,
    val port: Int = DEFAULT_PORT,
    val mode: ConnectionMode = ConnectionMode.USB_ADB,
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
