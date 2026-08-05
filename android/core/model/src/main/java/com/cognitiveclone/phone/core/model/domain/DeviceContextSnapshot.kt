package com.cognitiveclone.phone.core.model.domain

enum class NetworkType { WIFI, CELLULAR, NONE, UNKNOWN }

/** Mirrors `PowerManager.getThermalStatus()`'s levels (API 29+; UNKNOWN below that or if unsupported). */
enum class ThermalStatus { NONE, LIGHT, MODERATE, SEVERE, CRITICAL, EMERGENCY, SHUTDOWN, UNKNOWN }

enum class BrightnessBucket { LOW, MEDIUM, HIGH, UNKNOWN }

enum class OrientationState { PORTRAIT, LANDSCAPE, UNKNOWN }

/**
 * Module 7 — point-in-time device context. Every field degrades gracefully
 * (nullable or UNKNOWN) rather than failing the whole snapshot when a
 * given signal is unsupported on a particular device/API level. No
 * special runtime permission is required for any field here; only
 * [isDoNotDisturbOn] depends on Notification Policy Access, which is
 * optional and independently gated (null when not granted).
 */
data class DeviceContextSnapshot(
    val timestampEpochMs: Long,
    val batteryPercent: Int,
    val isCharging: Boolean,
    val isPowerSaveMode: Boolean,
    val isHeadphonesConnected: Boolean,
    val isBluetoothAudioConnected: Boolean,
    val networkType: NetworkType,
    val isWifiEnabled: Boolean,
    val isDoNotDisturbOn: Boolean?,
    val brightnessBucket: BrightnessBucket,
    val thermalStatus: ThermalStatus,
    val orientation: OrientationState,
    val timeZoneOffsetMinutes: Int,
    val localTimeBucket: String,
)
