package com.cognitiveclone.watch

import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager

data class PpgSensorInfo(
    val name: String,
    val stringType: String,
    val vendor: String,
    val channelIndex: Int,
)

/**
 * SensorManager adapter for Aspen builds that publish raw optical samples.
 *
 * The sensor POC still needs to confirm the exact Aspen string type and value
 * layout. Until then discovery is intentionally conservative: computed
 * TYPE_HEART_RATE/TYPE_HEART_BEAT endpoints are never mistaken for raw PPG.
 */
class PpgSensorAdapter(private val sensorManager: SensorManager) {
    private val sensor: Sensor? = sensorManager.getSensorList(Sensor.TYPE_ALL)
        .asSequence()
        .filter(::looksLikeRawPpg)
        .sortedWith(compareBy<Sensor> { it.isWakeUpSensor }.thenBy { it.name })
        .firstOrNull()

    val info: PpgSensorInfo? = sensor?.let {
        PpgSensorInfo(
            name = it.name,
            stringType = it.stringType,
            vendor = it.vendor,
            channelIndex = PRIMARY_PPG_CHANNEL,
        )
    }

    fun register(listener: SensorEventListener): Boolean = sensor?.let {
        sensorManager.registerListener(listener, it, PPG_SAMPLE_PERIOD_US, 0)
    } ?: false

    fun isPpgEvent(event: SensorEvent): Boolean = event.sensor == sensor

    fun sample(event: SensorEvent): Float? = event.values.getOrNull(PRIMARY_PPG_CHANNEL)
        ?.takeIf { it.isFinite() }

    private fun looksLikeRawPpg(sensor: Sensor): Boolean {
        if (sensor.type == Sensor.TYPE_HEART_RATE || sensor.type == Sensor.TYPE_HEART_BEAT) return false
        val identity = "${sensor.name} ${sensor.stringType}".lowercase()
        return RAW_PPG_MARKERS.any(identity::contains)
    }

    companion object {
        private const val PRIMARY_PPG_CHANNEL = 0
        private const val PPG_SAMPLE_PERIOD_US = 20_000
        private val RAW_PPG_MARKERS = listOf("ppg", "photoplethysm", "optical pulse")
    }
}
