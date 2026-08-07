package com.cognitiveclone.watch

import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.util.UUID

data class WatchSnapshot(
    val activity: Double,
    val activityConfidence: Double,
    val motionVariability: Double,
    val stillnessMinutes: Double,
    val heartRateBpm: Double?,
    val heartRateBaseline: Double?,
    val heartRateQuality: Double,
    val wristTemperatureC: Double?,
    val wristTemperatureBaselineC: Double?,
    val wristTemperatureQuality: Double,
    val battery: Double?,
    val baselineMaturity: Double,
    val interventionActive: Boolean = false,
)

object WatchProtocol {
    const val PAIRING_TOKEN = "watch-mock-trusted"
    private const val SCHEMA_VERSION = "1.0"

    fun registration(deviceId: String, capabilities: List<SensorCapability>) = JSONObject().apply {
        put("type", "watch_register")
        put("schemaVersion", SCHEMA_VERSION)
        put("deviceId", deviceId)
        put("deviceName", "Samsung ${Build.MODEL}")
        put("firmwareVersion", BuildConfig.VERSION_NAME)
        put("transportMode", "direct_backend")
        put("pairingToken", PAIRING_TOKEN)
        put("capabilities", JSONArray().apply {
            capabilities.forEach { item ->
                put(JSONObject().apply {
                    put("name", item.name)
                    put("state", item.state)
                    put("notes", item.notes)
                })
            }
        })
    }

    fun feature(
        deviceId: String,
        sessionId: String,
        sessionToken: String,
        sequence: Long,
        value: WatchSnapshot,
    ) = JSONObject().apply {
        val now = Instant.now().toString()
        val hrDelta = relativeDelta(value.heartRateBpm, value.heartRateBaseline)
        val tempDelta = value.wristTemperatureC?.let { current ->
            value.wristTemperatureBaselineC?.let { current - it }
        }
        put("type", "watch_feature")
        put("schemaVersion", SCHEMA_VERSION)
        put("eventId", UUID.randomUUID().toString())
        put("deviceId", deviceId)
        put("sessionId", sessionId)
        put("sessionToken", sessionToken)
        put("sequenceNumber", sequence)
        put("sampleTimestamp", now)
        put("transportMode", "direct_backend")
        put("activityLevel", value.activity.coerceIn(0.0, 1.0))
        put("activityConfidence", value.activityConfidence.coerceIn(0.0, 1.0))
        put("motionVariability", value.motionVariability.coerceIn(0.0, 1.0))
        put("motionIntensity", value.activity.coerceIn(0.0, 1.0))
        put("stillnessDurationMinutes", value.stillnessMinutes.coerceAtLeast(0.0))
        put("movementResetDetected", false)
        put("hrTrend", trend(hrDelta, 0.06))
        putNullable("hrRelativeToBaseline", hrDelta)
        put("hrSignalQuality", value.heartRateQuality.coerceIn(0.0, 1.0))
        put("skinTempTrend", trend(tempDelta, 0.25))
        putNullable("skinTempRelativeToBaseline", tempDelta)
        put("skinTempSignalQuality", value.wristTemperatureQuality.coerceIn(0.0, 1.0))
        putNullable("batteryLevel", value.battery)
        put("watchWorn", value.heartRateBpm != null)
        put("baselineMaturity", value.baselineMaturity.coerceIn(0.0, 1.0))
        val modalities = listOf(value.activityConfidence, value.heartRateQuality, value.wristTemperatureQuality)
        val coverage = modalities.count { it > 0.0 } / modalities.size.toDouble()
        put("sampleCoverage", coverage)
        put("signalFreshnessMs", 0)
        put("missingnessRatio", 1.0 - coverage)
        put("confidenceScore", modalities.average().coerceIn(0.0, 1.0))
        put("interventionActive", value.interventionActive)
        put("interventionCompleted", false)
        put("interventionCancelled", false)
    }

    fun heartbeat(deviceId: String, sessionId: String, sessionToken: String, battery: Double?) =
        JSONObject().apply {
            put("type", "watch_heartbeat")
            put("deviceId", deviceId)
            put("sessionId", sessionId)
            put("sessionToken", sessionToken)
            put("timestamp", Instant.now().toString())
            put("queueSize", 0)
            putNullable("batteryLevel", battery)
        }

    fun commandAck(
        commandId: String,
        deviceId: String,
        sessionId: String,
        sessionToken: String,
        status: String,
        detail: String,
    ) = JSONObject().apply {
        put("type", "watch_command_ack")
        put("commandId", commandId)
        put("deviceId", deviceId)
        put("sessionId", sessionId)
        put("sessionToken", sessionToken)
        put("status", status)
        put("detail", detail)
        put("timestamp", Instant.now().toString())
    }

    private fun relativeDelta(value: Double?, baseline: Double?): Double? =
        if (value == null || baseline == null || baseline == 0.0) null else (value - baseline) / baseline

    private fun trend(delta: Double?, threshold: Double): String = when {
        delta == null -> "unavailable"
        delta > threshold -> "rising"
        delta < -threshold -> "falling"
        else -> "stable"
    }

    private fun JSONObject.putNullable(key: String, value: Any?) {
        put(key, value ?: JSONObject.NULL)
    }
}
