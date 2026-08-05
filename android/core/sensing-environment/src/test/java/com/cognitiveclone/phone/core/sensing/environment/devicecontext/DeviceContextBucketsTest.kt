package com.cognitiveclone.phone.core.sensing.environment.devicecontext

import android.content.res.Configuration
import android.os.PowerManager
import com.cognitiveclone.phone.core.model.domain.BrightnessBucket
import com.cognitiveclone.phone.core.model.domain.OrientationState
import com.cognitiveclone.phone.core.model.domain.ThermalStatus
import org.junit.Assert.assertEquals
import org.junit.Test

class DeviceContextBucketsTest {

    @Test
    fun `brightness buckets follow the 0-255 thresholds`() {
        assertEquals(BrightnessBucket.UNKNOWN, DeviceContextBuckets.brightnessBucket(null))
        assertEquals(BrightnessBucket.UNKNOWN, DeviceContextBuckets.brightnessBucket(-1))
        assertEquals(BrightnessBucket.LOW, DeviceContextBuckets.brightnessBucket(0))
        assertEquals(BrightnessBucket.LOW, DeviceContextBuckets.brightnessBucket(84))
        assertEquals(BrightnessBucket.MEDIUM, DeviceContextBuckets.brightnessBucket(85))
        assertEquals(BrightnessBucket.MEDIUM, DeviceContextBuckets.brightnessBucket(170))
        assertEquals(BrightnessBucket.HIGH, DeviceContextBuckets.brightnessBucket(171))
        assertEquals(BrightnessBucket.HIGH, DeviceContextBuckets.brightnessBucket(255))
    }

    @Test
    fun `thermal status maps every PowerManager constant and defaults to UNKNOWN`() {
        assertEquals(ThermalStatus.NONE, DeviceContextBuckets.thermalStatusFrom(PowerManager.THERMAL_STATUS_NONE))
        assertEquals(ThermalStatus.LIGHT, DeviceContextBuckets.thermalStatusFrom(PowerManager.THERMAL_STATUS_LIGHT))
        assertEquals(ThermalStatus.MODERATE, DeviceContextBuckets.thermalStatusFrom(PowerManager.THERMAL_STATUS_MODERATE))
        assertEquals(ThermalStatus.SEVERE, DeviceContextBuckets.thermalStatusFrom(PowerManager.THERMAL_STATUS_SEVERE))
        assertEquals(ThermalStatus.CRITICAL, DeviceContextBuckets.thermalStatusFrom(PowerManager.THERMAL_STATUS_CRITICAL))
        assertEquals(ThermalStatus.EMERGENCY, DeviceContextBuckets.thermalStatusFrom(PowerManager.THERMAL_STATUS_EMERGENCY))
        assertEquals(ThermalStatus.SHUTDOWN, DeviceContextBuckets.thermalStatusFrom(PowerManager.THERMAL_STATUS_SHUTDOWN))
        assertEquals(ThermalStatus.UNKNOWN, DeviceContextBuckets.thermalStatusFrom(null))
        assertEquals(ThermalStatus.UNKNOWN, DeviceContextBuckets.thermalStatusFrom(-1))
    }

    @Test
    fun `orientation maps portrait and landscape, else UNKNOWN`() {
        assertEquals(OrientationState.PORTRAIT, DeviceContextBuckets.orientationFrom(Configuration.ORIENTATION_PORTRAIT))
        assertEquals(OrientationState.LANDSCAPE, DeviceContextBuckets.orientationFrom(Configuration.ORIENTATION_LANDSCAPE))
        assertEquals(OrientationState.UNKNOWN, DeviceContextBuckets.orientationFrom(Configuration.ORIENTATION_UNDEFINED))
    }

    @Test
    fun `local time bucket follows the documented hour ranges`() {
        assertEquals("night", DeviceContextBuckets.localTimeBucket(0))
        assertEquals("night", DeviceContextBuckets.localTimeBucket(4))
        assertEquals("morning", DeviceContextBuckets.localTimeBucket(5))
        assertEquals("morning", DeviceContextBuckets.localTimeBucket(11))
        assertEquals("afternoon", DeviceContextBuckets.localTimeBucket(12))
        assertEquals("afternoon", DeviceContextBuckets.localTimeBucket(16))
        assertEquals("evening", DeviceContextBuckets.localTimeBucket(17))
        assertEquals("evening", DeviceContextBuckets.localTimeBucket(20))
        assertEquals("night", DeviceContextBuckets.localTimeBucket(21))
        assertEquals("night", DeviceContextBuckets.localTimeBucket(23))
    }
}
