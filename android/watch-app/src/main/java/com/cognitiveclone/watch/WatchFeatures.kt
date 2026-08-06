package com.cognitiveclone.watch

import kotlin.math.abs
import kotlin.math.sqrt

data class DerivedWatchFeatures(
    val activityLevel: Double,
    val activityConfidence: Double,
    val motionVariability: Double,
    val stillnessMinutes: Double,
    val movementResetDetected: Boolean,
    val skinTempTrend: String,
    val skinTempRelativeToBaseline: Double?,
    val skinTempQuality: Double,
    val baselineMaturity: Double,
    val sampleCoverage: Double,
    val confidenceScore: Double,
)

/**
 * Privacy boundary for the watch. Raw sensor samples are retained only in
 * bounded memory and converted to unitless/relative features before transport.
 */
class WatchFeatureAccumulator {
    private data class Sample(val timeMs: Long, val value: Double)

    private val motion = ArrayDeque<Sample>()
    private val skinTemperature = ArrayDeque<Sample>()
    private val baselineTemperature = ArrayDeque<Double>()
    private var stillnessStartedMs: Long? = null
    private var previousActivity = 0.0
    private var movementReset = false

    @Synchronized
    fun addAcceleration(timeMs: Long, x: Float, y: Float, z: Float) {
        val magnitude = sqrt((x * x + y * y + z * z).toDouble())
        val normalizedMotion = (abs(magnitude - EARTH_GRAVITY) / 6.0).coerceIn(0.0, 1.0)
        motion.addLast(Sample(timeMs, normalizedMotion))
        trim(motion, timeMs - MOTION_WINDOW_MS)
    }

    @Synchronized
    fun addSkinTemperature(timeMs: Long, value: Float) {
        val temperature = value.toDouble()
        if (!temperature.isFinite() || temperature !in PLAUSIBLE_TEMP_RANGE) return
        skinTemperature.addLast(Sample(timeMs, temperature))
        baselineTemperature.addLast(temperature)
        while (baselineTemperature.size > BASELINE_SAMPLE_LIMIT) baselineTemperature.removeFirst()
        trim(skinTemperature, timeMs - TEMPERATURE_WINDOW_MS)
    }

    @Synchronized
    fun snapshot(nowMs: Long): DerivedWatchFeatures {
        trim(motion, nowMs - MOTION_WINDOW_MS)
        trim(skinTemperature, nowMs - TEMPERATURE_WINDOW_MS)

        val motionValues = motion.map { it.value }
        val activity = motionValues.averageOrZero().coerceIn(0.0, 1.0)
        val variability = if (motionValues.size > 1) {
            sqrt(motionValues.sumOf { (it - activity) * (it - activity) } / motionValues.size)
                .coerceIn(0.0, 1.0)
        } else 0.0

        if (activity < STILLNESS_THRESHOLD) {
            if (stillnessStartedMs == null) stillnessStartedMs = nowMs
        } else {
            if (stillnessStartedMs != null && previousActivity < STILLNESS_THRESHOLD && activity >= 0.2) {
                movementReset = true
            }
            stillnessStartedMs = null
        }
        previousActivity = activity

        val baseline = baselineTemperature.medianOrNull()
        val recentTemp = skinTemperature.map { it.value }.averageOrNull()
        val tempDelta = if (baseline != null && recentTemp != null) recentTemp - baseline else null
        val tempTrend = when {
            tempDelta == null -> "unavailable"
            tempDelta > 0.15 -> "rising"
            tempDelta < -0.15 -> "falling"
            else -> "stable"
        }
        val baselineMaturity = (baselineTemperature.size / BASELINE_MATURE_SAMPLES.toDouble()).coerceIn(0.0, 1.0)
        val expectedMotionSamples = MOTION_WINDOW_MS / EXPECTED_MOTION_INTERVAL_MS
        val coverage = (motion.size / expectedMotionSamples.toDouble()).coerceIn(0.0, 1.0)
        val tempQuality = if (recentTemp == null) 0.0 else baselineMaturity
        val reset = movementReset
        movementReset = false

        return DerivedWatchFeatures(
            activityLevel = activity,
            activityConfidence = coverage,
            motionVariability = variability,
            stillnessMinutes = stillnessStartedMs?.let { (nowMs - it) / 60_000.0 } ?: 0.0,
            movementResetDetected = reset,
            skinTempTrend = tempTrend,
            skinTempRelativeToBaseline = if (baselineMaturity >= 0.3) tempDelta else null,
            skinTempQuality = tempQuality,
            baselineMaturity = baselineMaturity,
            sampleCoverage = coverage,
            confidenceScore = (coverage * 0.75 + tempQuality * 0.25).coerceIn(0.0, 1.0),
        )
    }

    private fun trim(samples: ArrayDeque<Sample>, cutoffMs: Long) {
        while (samples.firstOrNull()?.timeMs?.let { it < cutoffMs } == true) samples.removeFirst()
    }

    private fun List<Double>.averageOrZero() = if (isEmpty()) 0.0 else average()
    private fun List<Double>.averageOrNull() = if (isEmpty()) null else average()
    private fun Collection<Double>.medianOrNull(): Double? {
        if (isEmpty()) return null
        val sorted = sorted()
        val middle = sorted.size / 2
        return if (sorted.size % 2 == 0) (sorted[middle - 1] + sorted[middle]) / 2.0 else sorted[middle]
    }

    companion object {
        private const val EARTH_GRAVITY = 9.80665
        private const val MOTION_WINDOW_MS = 30_000L
        private const val TEMPERATURE_WINDOW_MS = 120_000L
        private const val EXPECTED_MOTION_INTERVAL_MS = 40L
        private const val STILLNESS_THRESHOLD = 0.08
        private const val BASELINE_SAMPLE_LIMIT = 720
        private const val BASELINE_MATURE_SAMPLES = 120
        private val PLAUSIBLE_TEMP_RANGE = -20.0..80.0
    }
}
