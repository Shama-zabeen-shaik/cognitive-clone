package com.cognitiveclone.watch

import kotlin.math.abs
import kotlin.math.sqrt

data class HeartRateEstimate(
    val bpm: Double?,
    val trend: String,
    val relativeToBaseline: Double?,
    val signalQuality: Double,
    val baselineMaturity: Double,
    val sampleCoverage: Double,
    val status: String,
)

/**
 * Lightweight, time-domain PPG estimator for sensor bring-up.
 *
 * Raw optical samples never leave this object. An estimate is emitted only
 * when the sampling cadence, pulse intervals, waveform amplitude, and motion
 * gate all pass. This is deliberately a replaceable POC, not a medical-grade
 * heart-rate implementation.
 */
class PpgHeartRateEstimator {
    private data class Sample(val timeMs: Long, val value: Double)
    private data class MotionSample(val timeMs: Long, val value: Double)
    private data class AcceptedEstimate(val timeMs: Long, val bpm: Double)

    private val ppg = ArrayDeque<Sample>()
    private val motion = ArrayDeque<MotionSample>()
    private val baseline = ArrayDeque<Double>()
    private val accepted = ArrayDeque<AcceptedEstimate>()

    @Synchronized
    fun addPpgSample(timeMs: Long, value: Float) {
        val sample = value.toDouble()
        if (!sample.isFinite()) return
        if (ppg.lastOrNull()?.timeMs?.let { timeMs <= it } == true) return
        ppg.addLast(Sample(timeMs, sample))
        trim(timeMs)
    }

    @Synchronized
    fun addAcceleration(timeMs: Long, x: Float, y: Float, z: Float) {
        val magnitude = sqrt((x * x + y * y + z * z).toDouble())
        val normalized = (abs(magnitude - EARTH_GRAVITY) / MOTION_SCALE).coerceIn(0.0, 1.0)
        motion.addLast(MotionSample(timeMs, normalized))
        trim(timeMs)
    }

    @Synchronized
    fun estimate(nowMs: Long): HeartRateEstimate {
        trim(nowMs)
        val maturity = (baseline.size / BASELINE_MATURE_ESTIMATES.toDouble()).coerceIn(0.0, 1.0)
        if (ppg.size < MIN_SAMPLES) return unavailable(maturity, 0.0, "collecting_ppg")

        val samples = ppg.toList()
        val durationMs = samples.last().timeMs - samples.first().timeMs
        val coverage = (durationMs / WINDOW_MS.toDouble()).coerceIn(0.0, 1.0)
        if (durationMs < MIN_WINDOW_MS) return unavailable(maturity, coverage, "collecting_ppg")

        val intervalsMs = samples.zipWithNext { left, right -> (right.timeMs - left.timeMs).toDouble() }
        val medianSampleInterval = intervalsMs.medianOrNull()
            ?: return unavailable(maturity, coverage, "invalid_sample_timing")
        val sampleRateHz = 1_000.0 / medianSampleInterval
        if (sampleRateHz !in MIN_SAMPLE_RATE_HZ..MAX_SAMPLE_RATE_HZ) {
            return unavailable(maturity, coverage, "unsupported_sample_rate")
        }
        val timingCoverage = intervalsMs.count { it <= medianSampleInterval * MAX_SAMPLE_GAP_FACTOR } /
            intervalsMs.size.toDouble()
        if (timingCoverage < MIN_TIMING_COVERAGE) {
            return unavailable(maturity, coverage * timingCoverage, "irregular_sample_timing")
        }

        val motionLevel = motion.map { it.value }.averageOrZero()
        if (motionLevel > MAX_MOTION_LEVEL) {
            return unavailable(maturity, coverage, "motion_artifact")
        }

        val raw = samples.map { it.value }
        val highPassWindow = (sampleRateHz * HIGH_PASS_SECONDS).toInt().coerceAtLeast(3)
        val lowPassWindow = (sampleRateHz * LOW_PASS_SECONDS).toInt().coerceAtLeast(1)
        val detrended = subtractMovingAverage(raw, highPassWindow)
        val filtered = movingAverage(detrended, lowPassWindow)
        val center = filtered.medianOrNull() ?: 0.0
        val deviation = filtered.map { abs(it - center) }.medianOrNull() ?: 0.0
        val rawRange = raw.percentile(0.90) - raw.percentile(0.10)
        val noise = filtered.zipWithNext { left, right -> abs(right - left) }.medianOrNull() ?: 0.0
        if (deviation <= MIN_NUMERIC_AMPLITUDE || rawRange <= MIN_NUMERIC_AMPLITUDE) {
            return unavailable(maturity, coverage, "flat_signal")
        }

        val threshold = center + PEAK_THRESHOLD_MAD * deviation
        val minPeakDistanceMs = 60_000.0 / MAX_BPM
        val peakIndices = mutableListOf<Int>()
        for (index in 1 until filtered.lastIndex) {
            if (filtered[index] <= threshold ||
                filtered[index] <= filtered[index - 1] ||
                filtered[index] < filtered[index + 1]
            ) continue

            val previousIndex = peakIndices.lastOrNull()
            if (previousIndex == null || samples[index].timeMs - samples[previousIndex].timeMs >= minPeakDistanceMs) {
                peakIndices += index
            } else if (filtered[index] > filtered[previousIndex]) {
                peakIndices[peakIndices.lastIndex] = index
            }
        }

        val beatIntervals = peakIndices.zipWithNext { left, right ->
            (samples[right].timeMs - samples[left].timeMs).toDouble()
        }.filter { interval -> interval in (60_000.0 / MAX_BPM)..(60_000.0 / MIN_BPM) }
        if (beatIntervals.size < MIN_BEAT_INTERVALS) {
            return unavailable(maturity, coverage, "insufficient_pulses")
        }

        val medianBeatInterval = beatIntervals.medianOrNull()
            ?: return unavailable(maturity, coverage, "insufficient_pulses")
        val bpm = 60_000.0 / medianBeatInterval
        val intervalMad = beatIntervals.map { abs(it - medianBeatInterval) }.medianOrNull() ?: medianBeatInterval
        val regularity = (1.0 - (intervalMad / medianBeatInterval) / MAX_INTERVAL_VARIATION).coerceIn(0.0, 1.0)
        val waveformScore = ((rawRange / (noise.coerceAtLeast(MIN_NUMERIC_AMPLITUDE)) - MIN_WAVEFORM_RATIO) /
            WAVEFORM_RATIO_SPAN).coerceIn(0.0, 1.0)
        val motionScore = (1.0 - motionLevel / MAX_MOTION_LEVEL).coerceIn(0.0, 1.0)
        val quality = (coverage * timingCoverage * regularity * waveformScore * motionScore).coerceIn(0.0, 1.0)
        if (bpm !in MIN_BPM..MAX_BPM || quality < MIN_SIGNAL_QUALITY) {
            return unavailable(maturity, coverage, "low_signal_quality", quality)
        }

        val previousBpm = accepted.takeLast(TREND_LOOKBACK).map { it.bpm }.averageOrNull()
        val trend = when {
            previousBpm == null -> "stable"
            bpm - previousBpm > TREND_THRESHOLD_BPM -> "rising"
            bpm - previousBpm < -TREND_THRESHOLD_BPM -> "falling"
            else -> "stable"
        }
        val baselineMedian = baseline.medianOrNull()
        val relative = if (maturity >= MIN_BASELINE_MATURITY) baselineMedian?.let { bpm - it } else null

        if (accepted.lastOrNull()?.timeMs != nowMs) {
            accepted.addLast(AcceptedEstimate(nowMs, bpm))
            baseline.addLast(bpm)
            while (accepted.size > TREND_HISTORY_LIMIT) accepted.removeFirst()
            while (baseline.size > BASELINE_SAMPLE_LIMIT) baseline.removeFirst()
        }

        return HeartRateEstimate(
            bpm = bpm,
            trend = trend,
            relativeToBaseline = relative,
            signalQuality = quality,
            baselineMaturity = maturity,
            sampleCoverage = coverage,
            status = "estimating",
        )
    }

    private fun unavailable(
        maturity: Double,
        coverage: Double,
        status: String,
        quality: Double = 0.0,
    ) = HeartRateEstimate(
        bpm = null,
        trend = "unavailable",
        relativeToBaseline = null,
        signalQuality = quality.coerceIn(0.0, 1.0),
        baselineMaturity = maturity,
        sampleCoverage = coverage.coerceIn(0.0, 1.0),
        status = status,
    )

    private fun trim(nowMs: Long) {
        val cutoff = nowMs - WINDOW_MS
        while (ppg.firstOrNull()?.timeMs?.let { it < cutoff } == true) ppg.removeFirst()
        while (motion.firstOrNull()?.timeMs?.let { it < cutoff } == true) motion.removeFirst()
    }

    private fun subtractMovingAverage(values: List<Double>, window: Int): List<Double> {
        val result = ArrayList<Double>(values.size)
        var sum = 0.0
        for (index in values.indices) {
            sum += values[index]
            if (index >= window) sum -= values[index - window]
            val count = minOf(index + 1, window)
            result += values[index] - sum / count
        }
        return result
    }

    private fun movingAverage(values: List<Double>, window: Int): List<Double> {
        if (window <= 1) return values
        val result = ArrayList<Double>(values.size)
        var sum = 0.0
        for (index in values.indices) {
            sum += values[index]
            if (index >= window) sum -= values[index - window]
            result += sum / minOf(index + 1, window)
        }
        return result
    }

    private fun List<Double>.averageOrZero() = if (isEmpty()) 0.0 else average()
    private fun Collection<Double>.averageOrNull() = if (isEmpty()) null else average()
    private fun Collection<Double>.medianOrNull(): Double? {
        if (isEmpty()) return null
        val sorted = sorted()
        val middle = sorted.size / 2
        return if (sorted.size % 2 == 0) (sorted[middle - 1] + sorted[middle]) / 2.0 else sorted[middle]
    }

    private fun List<Double>.percentile(fraction: Double): Double {
        if (isEmpty()) return 0.0
        val sorted = sorted()
        return sorted[((sorted.lastIndex * fraction).toInt()).coerceIn(0, sorted.lastIndex)]
    }

    companion object {
        private const val EARTH_GRAVITY = 9.80665
        private const val MOTION_SCALE = 6.0
        private const val WINDOW_MS = 12_000L
        private const val MIN_WINDOW_MS = 8_000L
        private const val MIN_SAMPLES = 80
        private const val MIN_SAMPLE_RATE_HZ = 10.0
        private const val MAX_SAMPLE_RATE_HZ = 250.0
        private const val MAX_SAMPLE_GAP_FACTOR = 2.5
        private const val MIN_TIMING_COVERAGE = 0.90
        private const val HIGH_PASS_SECONDS = 0.75
        private const val LOW_PASS_SECONDS = 0.10
        private const val PEAK_THRESHOLD_MAD = 0.75
        private const val MIN_BPM = 35.0
        private const val MAX_BPM = 200.0
        private const val MIN_BEAT_INTERVALS = 5
        private const val MAX_INTERVAL_VARIATION = 0.20
        private const val MIN_WAVEFORM_RATIO = 2.0
        private const val WAVEFORM_RATIO_SPAN = 8.0
        private const val MAX_MOTION_LEVEL = 0.18
        private const val MIN_SIGNAL_QUALITY = 0.35
        private const val MIN_NUMERIC_AMPLITUDE = 1e-9
        private const val TREND_THRESHOLD_BPM = 3.0
        private const val TREND_LOOKBACK = 3
        private const val TREND_HISTORY_LIMIT = 12
        private const val BASELINE_MATURE_ESTIMATES = 60
        private const val BASELINE_SAMPLE_LIMIT = 720
        private const val MIN_BASELINE_MATURITY = 0.30
    }
}
