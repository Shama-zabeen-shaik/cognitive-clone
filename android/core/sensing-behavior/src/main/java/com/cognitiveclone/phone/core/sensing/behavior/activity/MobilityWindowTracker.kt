package com.cognitiveclone.phone.core.sensing.behavior.activity

import com.cognitiveclone.phone.core.model.domain.ActivitySnapshot
import com.cognitiveclone.phone.core.model.domain.ActivityType
import com.cognitiveclone.phone.core.model.domain.MobilitySummary

/**
 * Pure, Android-framework-free rolling-window accumulator behind
 * [RealActivityProvider]. Fed a sequence of activity-transition events (an
 * "entered [ActivityType]" at some epoch-ms timestamp), it computes a
 * [MobilitySummary] over the trailing [windowMs] window on demand via
 * [summarize] -- kept separate from the Android Activity Recognition glue
 * so the accumulation math is unit-testable without Robolectric.
 *
 * Step-count simplification (documented, not silently faked as real
 * sensor data): this tracker does not read `Sensor.TYPE_STEP_COUNTER`.
 * [MobilitySummary.stepCountDelta] is instead approximated as the in-window
 * WALKING/RUNNING duration times an assumed steps-per-minute constant. This
 * is a deliberate scope simplification -- callers should treat it as an
 * estimate, not a step-counter reading.
 */
class MobilityWindowTracker(
    private val windowMs: Long = DEFAULT_WINDOW_MS,
) {
    private data class Transition(val activityType: ActivityType, val atEpochMs: Long)

    private val transitions = mutableListOf<Transition>()

    /** Records a new "entered [activityType]" transition observed at [atEpochMs]. */
    @Synchronized
    fun recordTransition(activityType: ActivityType, atEpochMs: Long) {
        transitions.add(Transition(activityType, atEpochMs))
        // Keep two windows of history so a summarize() call slightly behind
        // "now" still has the transition that was current at window start;
        // anything older than that can never contribute to a future window.
        val cutoff = atEpochMs - windowMs * 2
        transitions.removeAll { it.atEpochMs < cutoff }
    }

    /** Computes a [MobilitySummary] for the trailing [windowMs] window ending at [nowEpochMs]. */
    @Synchronized
    fun summarize(nowEpochMs: Long): MobilitySummary {
        val windowStart = nowEpochMs - windowMs
        val relevant = transitions.filter { it.atEpochMs <= nowEpochMs }.sortedBy { it.atEpochMs }

        if (relevant.isEmpty()) {
            return MobilitySummary(
                windowStartEpochMs = windowStart,
                windowEndEpochMs = nowEpochMs,
                current = defaultSnapshot(nowEpochMs),
                stepCountDelta = 0,
                stationaryDurationMs = 0L,
                movementDurationMs = 0L,
            )
        }

        var stationaryMs = 0L
        var movementMs = 0L
        var walkRunMs = 0L

        for (i in relevant.indices) {
            val segmentStart = relevant[i].atEpochMs
            val segmentEnd = if (i + 1 < relevant.size) relevant[i + 1].atEpochMs else nowEpochMs
            if (segmentEnd <= windowStart) continue

            val clampedStart = segmentStart.coerceIn(windowStart, nowEpochMs)
            val clampedEnd = segmentEnd.coerceIn(windowStart, nowEpochMs)
            val durationMs = (clampedEnd - clampedStart).coerceAtLeast(0L)

            when (relevant[i].activityType) {
                ActivityType.STILL -> stationaryMs += durationMs
                ActivityType.WALKING, ActivityType.RUNNING -> {
                    movementMs += durationMs
                    walkRunMs += durationMs
                }
                ActivityType.CYCLING, ActivityType.IN_VEHICLE -> movementMs += durationMs
                ActivityType.UNKNOWN -> Unit
            }
        }

        val last = relevant.last()
        val current = ActivitySnapshot(
            activityType = last.activityType,
            confidencePercent = DEFAULT_CONFIDENCE_PERCENT,
            startedAtEpochMs = last.atEpochMs,
            currentDurationMs = (nowEpochMs - last.atEpochMs).coerceAtLeast(0L),
        )

        val stepCountDelta = ((walkRunMs / 60_000.0) * ASSUMED_STEPS_PER_MINUTE).toInt()

        return MobilitySummary(
            windowStartEpochMs = windowStart,
            windowEndEpochMs = nowEpochMs,
            current = current,
            stepCountDelta = stepCountDelta,
            stationaryDurationMs = stationaryMs,
            movementDurationMs = movementMs,
        )
    }

    private fun defaultSnapshot(nowEpochMs: Long): ActivitySnapshot = ActivitySnapshot(
        activityType = ActivityType.UNKNOWN,
        confidencePercent = 0,
        startedAtEpochMs = nowEpochMs,
        currentDurationMs = 0L,
    )

    companion object {
        const val DEFAULT_WINDOW_MS = 15 * 60 * 1000L
        private const val DEFAULT_CONFIDENCE_PERCENT = 75
        private const val ASSUMED_STEPS_PER_MINUTE = 100.0
    }
}
