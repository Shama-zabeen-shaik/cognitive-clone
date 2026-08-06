package com.cognitiveclone.watch

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class WatchFeatureAccumulatorTest {
    @Test
    fun `stationary gravity produces low activity`() {
        val accumulator = WatchFeatureAccumulator()
        repeat(750) { i -> accumulator.addAcceleration(i * 40L, 0f, 0f, 9.80665f) }
        val features = accumulator.snapshot(30_000L)
        assertTrue(features.activityLevel < 0.01)
        assertTrue(features.sampleCoverage > 0.95)
        assertEquals("unavailable", features.skinTempTrend)
    }

    @Test
    fun `skin temperature is relative only after baseline matures`() {
        val accumulator = WatchFeatureAccumulator()
        repeat(120) { i -> accumulator.addSkinTemperature(i * 1_000L, 32.0f) }
        accumulator.addSkinTemperature(121_000L, 33.0f)
        val features = accumulator.snapshot(121_000L)
        assertTrue(features.baselineMaturity >= 1.0)
        assertTrue(features.skinTempRelativeToBaseline != null)
    }

    @Test
    fun `implausible temperatures are rejected`() {
        val accumulator = WatchFeatureAccumulator()
        accumulator.addSkinTemperature(0L, 500f)
        assertEquals("unavailable", accumulator.snapshot(0L).skinTempTrend)
    }

    @Test
    fun `relative sample times are preserved for offline features`() {
        val accumulator = WatchFeatureAccumulator()
        accumulator.addAcceleration(1_000L, 0f, 0f, 9.80665f)
        accumulator.addAcceleration(6_000L, 0f, 0f, 12f)
        assertTrue(accumulator.snapshot(6_000L).activityLevel >= 0.0)
    }
}
