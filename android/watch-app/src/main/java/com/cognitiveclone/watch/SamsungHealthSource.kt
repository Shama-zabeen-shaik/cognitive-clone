package com.cognitiveclone.watch

import android.content.Context
import android.os.Handler
import android.os.Looper
import com.samsung.android.service.health.tracking.ConnectionListener
import com.samsung.android.service.health.tracking.HealthTracker
import com.samsung.android.service.health.tracking.HealthTrackerException
import com.samsung.android.service.health.tracking.HealthTrackingService
import com.samsung.android.service.health.tracking.data.DataPoint
import com.samsung.android.service.health.tracking.data.HealthTrackerType
import com.samsung.android.service.health.tracking.data.ValueKey

data class SensorCapability(val name: String, val state: String, val notes: String)

class SamsungHealthSource(
    context: Context,
    private val onHeartRate: (Double, Double) -> Unit,
    private val onWristTemperature: (Double, Double) -> Unit,
    private val onCapabilities: (List<SensorCapability>) -> Unit,
) {
    private val mainHandler = Handler(Looper.getMainLooper())
    private val service = HealthTrackingService(object : ConnectionListener {
        override fun onConnectionSuccess() {
            mainHandler.post { startTrackers() }
        }

        override fun onConnectionEnded() {
            mainHandler.post {
                stopTrackers()
                publishUnavailable("Samsung Health Sensor service disconnected")
            }
        }

        override fun onConnectionFailed(exception: HealthTrackerException) {
            mainHandler.post {
                publishUnavailable("Samsung Health Sensor connection failed: ${exception.errorCode}")
            }
        }
    }, context.applicationContext)

    private var heartRateTracker: HealthTracker? = null
    private var temperatureTracker: HealthTracker? = null

    fun start() {
        publishUnavailable("Connecting to Samsung Health Sensor service")
        service.connectService()
    }

    fun stop() {
        stopTrackers()
        service.disconnectService()
    }

    private fun startTrackers() {
        val supported = service.trackingCapability.supportHealthTrackerTypes.toSet()
        val heartRateType = when {
            HealthTrackerType.HEART_RATE_CONTINUOUS in supported -> HealthTrackerType.HEART_RATE_CONTINUOUS
            HealthTrackerType.HEART_RATE in supported -> HealthTrackerType.HEART_RATE
            else -> null
        }
        val temperatureType = when {
            HealthTrackerType.SKIN_TEMPERATURE_CONTINUOUS in supported -> HealthTrackerType.SKIN_TEMPERATURE_CONTINUOUS
            HealthTrackerType.SKIN_TEMPERATURE in supported -> HealthTrackerType.SKIN_TEMPERATURE
            else -> null
        }

        heartRateTracker = heartRateType?.let(service::getHealthTracker)?.also { tracker ->
            tracker.setEventListener(listener(
                read = { point -> point.getValue(ValueKey.HeartRateSet.HEART_RATE)?.toDouble() },
                status = { point -> point.getValue(ValueKey.HeartRateSet.HEART_RATE_STATUS) ?: -1 },
                validRange = 30.0..240.0,
                deliver = onHeartRate,
            ))
        }
        temperatureTracker = temperatureType?.let(service::getHealthTracker)?.also { tracker ->
            tracker.setEventListener(listener(
                read = { point -> point.getValue(ValueKey.SkinTemperatureSet.OBJECT_TEMPERATURE)?.toDouble() },
                status = { point -> point.getValue(ValueKey.SkinTemperatureSet.STATUS) ?: -1 },
                validRange = 15.0..45.0,
                deliver = onWristTemperature,
            ))
        }

        onCapabilities(
            baseCapabilities() + listOf(
                SensorCapability(
                    "heart_rate",
                    if (heartRateTracker != null) "verified_available" else "verified_unavailable",
                    if (heartRateTracker != null) "Processed BPM from Samsung Health Sensor SDK ${service.trackingCapability.version}"
                    else "No supported processed heart-rate tracker was reported",
                ),
                SensorCapability(
                    "skin_temperature",
                    if (temperatureTracker != null) "verified_available" else "verified_unavailable",
                    if (temperatureTracker != null) "Wrist skin temperature from Samsung Health Sensor SDK; not core body temperature"
                    else "No supported wrist skin-temperature tracker was reported",
                ),
            ),
        )
    }

    private fun listener(
        read: (DataPoint) -> Double?,
        status: (DataPoint) -> Int,
        validRange: ClosedFloatingPointRange<Double>,
        deliver: (Double, Double) -> Unit,
    ) = object : HealthTracker.TrackerEventListener {
        override fun onDataReceived(points: List<DataPoint>) {
            points.lastOrNull()?.let { point ->
                read(point)?.takeIf { it.isFinite() && it in validRange }?.let { value ->
                    deliver(value, if (status(point) == 0) 1.0 else 0.55)
                }
            }
        }

        override fun onFlushCompleted() = Unit
        override fun onError(error: HealthTracker.TrackerError) = Unit
    }

    private fun stopTrackers() {
        heartRateTracker?.unsetEventListener()
        temperatureTracker?.unsetEventListener()
        heartRateTracker = null
        temperatureTracker = null
    }

    private fun publishUnavailable(note: String) {
        onCapabilities(
            baseCapabilities() + listOf(
                SensorCapability("heart_rate", "temporarily_unavailable", note),
                SensorCapability("skin_temperature", "temporarily_unavailable", note),
            ),
        )
    }

    private fun baseCapabilities() = listOf(
        SensorCapability("accelerometer", "verified_available", "Android hardware sensor"),
        SensorCapability("battery", "verified_available", "Android battery manager"),
        SensorCapability("haptic_actuator", "verified_available", "Wear OS vibration actuator"),
        SensorCapability("display_prompts", "verified_available", "Wear OS display"),
        SensorCapability("background_sampling", "verified_available", "Foreground health service"),
        SensorCapability("direct_wifi", "verified_available", "Direct WebSocket transport"),
    )
}
