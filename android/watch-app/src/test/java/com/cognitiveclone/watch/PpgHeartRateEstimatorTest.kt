package com.cognitiveclone.watch

import kotlin.math.PI
import kotlin.math.sin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PpgHeartRateEstimatorTest {
    @Test
    fun `clean resting PPG produces BPM`() {
        val estimator = PpgHeartRateEstimator()
        addSyntheticPpg(estimator, bpm = 72.0)

        val estimate = estimator.estimate(LAST_SAMPLE_MS)

        assertNotNull(estimate.bpm)
        assertEquals(72.0, estimate.bpm!!, 2.0)
        assertEquals("stable", estimate.trend)
        assertTrue(estimate.signalQuality >= 0.35)
    }

    @Test
    fun `flat optical signal is unavailable`() {
        val estimator = PpgHeartRateEstimator()
        repeat(SAMPLE_COUNT) { index ->
            estimator.addPpgSample(index * SAMPLE_INTERVAL_MS, 1_000f)
        }

        val estimate = estimator.estimate(LAST_SAMPLE_MS)

        assertNull(estimate.bpm)
        assertEquals("flat_signal", estimate.status)
    }

    @Test
    fun `motion contaminated window is rejected`() {
        val estimator = PpgHeartRateEstimator()
        addSyntheticPpg(estimator, bpm = 80.0)
        repeat(SAMPLE_COUNT) { index ->
            estimator.addAcceleration(index * SAMPLE_INTERVAL_MS, 6f, 0f, 9.80665f)
        }

        val estimate = estimator.estimate(LAST_SAMPLE_MS)

        assertNull(estimate.bpm)
        assertEquals("motion_artifact", estimate.status)
    }

    @Test
    fun `physiological range supports elevated BPM`() {
        val estimator = PpgHeartRateEstimator()
        addSyntheticPpg(estimator, bpm = 150.0)

        val estimate = estimator.estimate(LAST_SAMPLE_MS)

        assertNotNull(estimate.bpm)
        assertEquals(150.0, estimate.bpm!!, 4.0)
    }

    private fun addSyntheticPpg(estimator: PpgHeartRateEstimator, bpm: Double) {
        repeat(SAMPLE_COUNT) { index ->
            val timeMs = index * SAMPLE_INTERVAL_MS
            val phase = 2.0 * PI * (bpm / 60.0) * (timeMs / 1_000.0)
            val deterministicNoise = 2.0 * sin(index * 1.731)
            val value = 10_000.0 + 140.0 * sin(phase) + 35.0 * sin(2.0 * phase) + deterministicNoise
            estimator.addPpgSample(timeMs, value.toFloat())
        }
    }

    companion object {
        private const val SAMPLE_INTERVAL_MS = 20L
        private const val SAMPLE_COUNT = 600
        private const val LAST_SAMPLE_MS = (SAMPLE_COUNT - 1) * SAMPLE_INTERVAL_MS
    }
}
