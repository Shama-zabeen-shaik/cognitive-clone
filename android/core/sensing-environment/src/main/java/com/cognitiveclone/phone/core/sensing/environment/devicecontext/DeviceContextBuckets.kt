package com.cognitiveclone.phone.core.sensing.environment.devicecontext

import android.content.res.Configuration
import android.os.PowerManager
import com.cognitiveclone.phone.core.model.domain.BrightnessBucket
import com.cognitiveclone.phone.core.model.domain.OrientationState
import com.cognitiveclone.phone.core.model.domain.ThermalStatus

/**
 * Module 7 pure mapping functions -- kept free of any `Context`/system-service
 * dependency so they're trivially unit-testable given a raw int/hour input.
 */
object DeviceContextBuckets {

    /** Screen brightness is read as a 0..255 raw value; LOW is under 85, MEDIUM is 85..170, HIGH is above 170. */
    fun brightnessBucket(rawBrightness: Int?): BrightnessBucket = when {
        rawBrightness == null || rawBrightness < 0 -> BrightnessBucket.UNKNOWN
        rawBrightness < 85 -> BrightnessBucket.LOW
        rawBrightness <= 170 -> BrightnessBucket.MEDIUM
        else -> BrightnessBucket.HIGH
    }

    /** Mirrors [PowerManager]'s THERMAL_STATUS_* ints (API 29+); anything unrecognized maps to UNKNOWN. */
    fun thermalStatusFrom(androidThermalStatus: Int?): ThermalStatus = when (androidThermalStatus) {
        PowerManager.THERMAL_STATUS_NONE -> ThermalStatus.NONE
        PowerManager.THERMAL_STATUS_LIGHT -> ThermalStatus.LIGHT
        PowerManager.THERMAL_STATUS_MODERATE -> ThermalStatus.MODERATE
        PowerManager.THERMAL_STATUS_SEVERE -> ThermalStatus.SEVERE
        PowerManager.THERMAL_STATUS_CRITICAL -> ThermalStatus.CRITICAL
        PowerManager.THERMAL_STATUS_EMERGENCY -> ThermalStatus.EMERGENCY
        PowerManager.THERMAL_STATUS_SHUTDOWN -> ThermalStatus.SHUTDOWN
        else -> ThermalStatus.UNKNOWN
    }

    fun orientationFrom(configOrientation: Int): OrientationState = when (configOrientation) {
        Configuration.ORIENTATION_PORTRAIT -> OrientationState.PORTRAIT
        Configuration.ORIENTATION_LANDSCAPE -> OrientationState.LANDSCAPE
        else -> OrientationState.UNKNOWN
    }

    /**
     * Buckets a local hour-of-day (0..23) into a coarse label: morning is
     * 5..11, afternoon is 12..16, evening is 17..20, and night covers
     * 21..23 plus 0..4.
     */
    fun localTimeBucket(hour: Int): String = when (hour) {
        in 5..11 -> "morning"
        in 12..16 -> "afternoon"
        in 17..20 -> "evening"
        else -> "night"
    }
}
