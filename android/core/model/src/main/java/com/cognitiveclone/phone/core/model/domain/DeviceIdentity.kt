package com.cognitiveclone.phone.core.model.domain

/** Static facts about this device collected once for the `register` frame. */
data class DeviceIdentity(
    val deviceId: String,
    val deviceName: String,
    val manufacturer: String,
    val model: String,
    val androidVersion: String,
    val appVersion: String,
    val abi: String,
)
