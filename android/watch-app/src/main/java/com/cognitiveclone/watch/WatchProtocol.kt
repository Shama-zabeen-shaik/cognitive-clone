package com.cognitiveclone.watch

import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.util.UUID

object WatchProtocol {
    const val SCHEMA_VERSION = "1.0"
    // Development pairing token accepted by the local backend. Replace with a
    // provisioned per-device token before any non-local deployment.
    const val LOCAL_PAIRING_TOKEN = "watch-mock-trusted"

    fun registration(
        deviceId: String,
        ppgSensorInfo: PpgSensorInfo?,
        processedHeartRateAvailable: Boolean,
    ): JSONObject = JSONObject().apply {
        put("type", "watch_register")
        put("schemaVersion", SCHEMA_VERSION)
        put("deviceId", deviceId)
        put("deviceName", "${Build.MANUFACTURER} ${Build.MODEL} Seventh Sense")
        put("firmwareVersion", Build.DISPLAY)
        put("transportMode", "direct_backend")
        put("pairingToken", LOCAL_PAIRING_TOKEN)
        put("capabilities", JSONArray().apply {
            put(capability("accelerometer", "verified_available", "Android SensorManager runtime source"))
            put(capability("gyroscope", "verified_available", "Android SensorManager runtime source"))
            put(capability("step_activity", "unknown", "Platform-specific step source not connected yet"))
            put(
                if (processedHeartRateAvailable) {
                    capability(
                        "heart_rate",
                        "verified_available",
                        "Processed BPM through Wear OS Health Services; capability checked at runtime",
                    )
                } else if (ppgSensorInfo == null) {
                    capability(
                        "heart_rate",
                        "temporarily_unavailable",
                        "PPG hardware reported by sensor POC, but no raw PPG SensorManager endpoint was discovered",
                    )
                } else {
                    capability(
                        "heart_rate",
                        "verified_available",
                        "BPM from unvalidated on-watch PPG POC: ${ppgSensorInfo.name} (${ppgSensorInfo.stringType})",
                    )
                }
            )
            put(
                if (Build.MANUFACTURER.equals("samsung", ignoreCase = true)) {
                    capability(
                        "skin_temperature",
                        "verified_available",
                        "Processed wrist skin temperature through Samsung Health Sensor SDK continuous tracker",
                    )
                } else {
                    capability("skin_temperature", "verified_available", "Aspen qti.sensor.skin_temp source")
                }
            )
            put(capability("ambient_light", "unknown", "Platform source not connected yet"))
            put(capability("wear_detection", "verified_unavailable", "No verified wear-detection endpoint"))
            put(capability("battery", "verified_available", "Android BatteryManager"))
            put(capability("haptic_actuator", "verified_available", "Android vibrator service"))
            put(capability("display_prompts", "verified_available", "Android watch display"))
            put(capability("button_feedback", "unknown", "Not yet mapped"))
            put(capability("background_sampling", "verified_available", "Foreground health service"))
            put(capability("phone_relay", "unknown", "Direct Wi-Fi backend transport used for validation"))
            put(capability("direct_wifi", "verified_available", "Android Wi-Fi feature present"))
        })
    }

    fun featureTemplate(
        deviceId: String,
        sequence: Long,
        features: DerivedWatchFeatures,
        heartRate: HeartRateEstimate,
        batteryLevel: Double?,
        charging: Boolean?,
    ): JSONObject = JSONObject().apply {
        put("type", "watch_feature")
        put("schemaVersion", SCHEMA_VERSION)
        put("eventId", UUID.randomUUID().toString())
        put("deviceId", deviceId)
        put("sequenceNumber", sequence)
        put("sampleTimestamp", Instant.now().toString())
        put("transportMode", "direct_backend")
        put("activityLevel", features.activityLevel)
        put("activityConfidence", features.activityConfidence)
        put("motionVariability", features.motionVariability)
        put("motionIntensity", features.activityLevel)
        put("stillnessDurationMinutes", features.stillnessMinutes)
        put("movementResetDetected", features.movementResetDetected)
        put("hrTrend", heartRate.trend)
        putNullable("hrRelativeToBaseline", heartRate.relativeToBaseline)
        put("hrSignalQuality", heartRate.signalQuality)
        put(
            "hrAlgorithm",
            if (heartRate.status.startsWith("health_services")) {
                "wear_health_services_processed_bpm_v1"
            } else HR_ALGORITHM
        )
        put("hrBaselineMaturity", heartRate.baselineMaturity)
        put("ppgSampleCoverage", heartRate.sampleCoverage)
        put("hrStatus", heartRate.status)
        put("skinTempTrend", features.skinTempTrend)
        putNullable("skinTempRelativeToBaseline", features.skinTempRelativeToBaseline)
        put("skinTempSignalQuality", features.skinTempQuality)
        putNullable("batteryLevel", batteryLevel)
        putNullable("batteryCharging", charging)
        put("watchWorn", JSONObject.NULL)
        put("baselineMaturity", maxOf(features.baselineMaturity, heartRate.baselineMaturity))
        put("sampleCoverage", features.sampleCoverage)
        put("signalFreshnessMs", 0)
        put("missingnessRatio", (1.0 - features.sampleCoverage).coerceIn(0.0, 1.0))
        put("confidenceScore", features.confidenceScore)
    }

    fun authorize(
        template: JSONObject,
        sessionId: String,
        sessionToken: String,
        clockOffsetMs: Long,
    ): JSONObject =
        JSONObject(template.toString()).apply {
            put("sessionId", sessionId)
            put("sessionToken", sessionToken)
            val deviceTimestamp = runCatching {
                Instant.parse(getString("sampleTimestamp")).toEpochMilli()
            }.getOrNull()
            if (deviceTimestamp != null) {
                put("sampleTimestamp", Instant.ofEpochMilli(deviceTimestamp + clockOffsetMs).toString())
            }
        }

    fun heartbeat(
        deviceId: String,
        sessionId: String,
        sessionToken: String,
        queueSize: Int,
        batteryLevel: Double?,
        clockOffsetMs: Long,
    ) = JSONObject().apply {
        put("type", "watch_heartbeat")
        put("deviceId", deviceId)
        put("sessionId", sessionId)
        put("sessionToken", sessionToken)
        put("timestamp", synchronizedNow(clockOffsetMs))
        put("queueSize", queueSize)
        putNullable("batteryLevel", batteryLevel)
    }

    fun commandAck(
        commandId: String,
        deviceId: String,
        sessionId: String,
        sessionToken: String,
        status: String,
        detail: String? = null,
        clockOffsetMs: Long,
    ) = JSONObject().apply {
        put("type", "watch_command_ack")
        put("commandId", commandId)
        put("deviceId", deviceId)
        put("sessionId", sessionId)
        put("sessionToken", sessionToken)
        put("status", status)
        putNullable("detail", detail)
        put("timestamp", synchronizedNow(clockOffsetMs))
    }

    private fun capability(name: String, state: String, notes: String) = JSONObject().apply {
        put("name", name)
        put("state", state)
        put("notes", notes)
    }

    private fun synchronizedNow(clockOffsetMs: Long): String =
        Instant.ofEpochMilli(System.currentTimeMillis() + clockOffsetMs).toString()

    private fun JSONObject.putNullable(key: String, value: Any?) {
        put(key, value ?: JSONObject.NULL)
    }

    private const val HR_ALGORITHM = "ppg_time_domain_poc_v1"
}
