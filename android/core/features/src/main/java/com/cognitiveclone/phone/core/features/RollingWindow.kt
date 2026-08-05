package com.cognitiveclone.phone.core.features

/**
 * Fixed-duration sliding window over timestamped numeric samples.
 *
 * [durationMs] `null` means unbounded (used for the [com.cognitiveclone.phone.core.model.domain.FeatureWindow.SESSION]
 * window, whose duration grows with the session rather than being fixed);
 * everything else uses the elapsed time since the oldest retained sample
 * as the effective duration for rate calculations.
 *
 * Every accessor prunes first, so the window always reflects "now" as of
 * the call, regardless of how long ago the last [add] happened.
 */
class RollingWindow(private val durationMs: Long?) {
    private val samples = ArrayDeque<Sample>()

    private data class Sample(val timestampEpochMs: Long, val value: Double)

    fun add(nowEpochMs: Long, value: Double) {
        samples.addLast(Sample(nowEpochMs, value))
        prune(nowEpochMs)
    }

    fun prune(nowEpochMs: Long) {
        val duration = durationMs ?: return
        val cutoff = nowEpochMs - duration
        while (samples.isNotEmpty() && samples.first().timestampEpochMs < cutoff) {
            samples.removeFirst()
        }
    }

    fun count(nowEpochMs: Long): Int {
        prune(nowEpochMs)
        return samples.size
    }

    fun sum(nowEpochMs: Long): Double {
        prune(nowEpochMs)
        return samples.sumOf { it.value }
    }

    fun mean(nowEpochMs: Long): Double? {
        prune(nowEpochMs)
        if (samples.isEmpty()) return null
        return samples.sumOf { it.value } / samples.size
    }

    /** Sum of sample values divided by elapsed window-minutes -- the right normalization for values that are themselves per-tick counts (e.g. bursts observed in that tick). */
    fun sumPerMinute(nowEpochMs: Long): Double {
        prune(nowEpochMs)
        val minutes = effectiveDurationMinutes(nowEpochMs)
        return if (minutes <= 0.0) 0.0 else samples.sumOf { it.value } / minutes
    }

    private fun effectiveDurationMinutes(nowEpochMs: Long): Double {
        val duration = durationMs ?: run {
            val oldest = samples.firstOrNull()?.timestampEpochMs ?: return 0.0
            nowEpochMs - oldest
        }
        return duration / 60_000.0
    }
}
