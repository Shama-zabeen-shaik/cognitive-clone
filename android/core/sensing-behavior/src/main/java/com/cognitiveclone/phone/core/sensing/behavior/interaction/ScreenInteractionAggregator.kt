package com.cognitiveclone.phone.core.sensing.behavior.interaction

import com.cognitiveclone.phone.core.model.domain.ScreenInteractionSummary
import java.time.Instant
import java.time.ZoneId

/**
 * Pure, Android-framework-free rolling-window aggregator behind
 * [RealScreenInteractionProvider]. Ingests raw [ScreenEvent]s via [ingest]
 * and folds them into a [ScreenInteractionSummary] on demand via
 * [summarize] -- kept separate from the `BroadcastReceiver` glue so the
 * aggregation math (unlock counting, rapid-unlock detection, late-night
 * flag) is unit-testable without a real receiver or Robolectric.
 *
 * Field definitions used here:
 * - a "session" is one ScreenOn paired with the next ScreenOff (or the
 *   window end, if the screen is still on);
 * - an "unlock" is one `ACTION_USER_PRESENT` event;
 * - a "rapid unlock" is an unlock within [rapidUnlockThresholdMs] of the
 *   previous unlock;
 * - an "interaction burst" is a session shorter than [burstThresholdMs];
 * - `sessionInteractionRatePerMinute` is the number of ScreenOn sessions
 *   started in the window, divided by the window length in minutes;
 * - "late night" is any in-window event whose local hour (in [zoneId])
 *   falls in `[lateNightStartHour, lateNightEndHour)`, wrapping past
 *   midnight when `lateNightStartHour > lateNightEndHour`.
 */
class ScreenInteractionAggregator(
    private val windowMs: Long = DEFAULT_WINDOW_MS,
    private val rapidUnlockThresholdMs: Long = DEFAULT_RAPID_UNLOCK_THRESHOLD_MS,
    private val burstThresholdMs: Long = DEFAULT_BURST_THRESHOLD_MS,
    private val lateNightStartHour: Int = DEFAULT_LATE_NIGHT_START_HOUR,
    private val lateNightEndHour: Int = DEFAULT_LATE_NIGHT_END_HOUR,
    private val zoneId: ZoneId = ZoneId.systemDefault(),
) {
    private val events = mutableListOf<ScreenEvent>()

    /** Records a new raw [event]. Never exposed further than this aggregator's summary output. */
    @Synchronized
    fun ingest(event: ScreenEvent) {
        events.add(event)
        val cutoff = event.atEpochMs - windowMs * 2
        events.removeAll { it.atEpochMs < cutoff }
    }

    /** Computes a [ScreenInteractionSummary] for the trailing [windowMs] window ending at [nowEpochMs]. */
    @Synchronized
    fun summarize(nowEpochMs: Long): ScreenInteractionSummary {
        val windowStart = nowEpochMs - windowMs
        val relevant = events.filter { it.atEpochMs in windowStart..nowEpochMs }.sortedBy { it.atEpochMs }

        var screenOnDurationMs = 0L
        var interactionBurstCount = 0
        var screenOnSessionCount = 0
        var openSessionStart: Long? = null

        for (event in relevant) {
            when (event) {
                is ScreenEvent.ScreenOn -> {
                    openSessionStart = event.atEpochMs
                    screenOnSessionCount++
                }
                is ScreenEvent.ScreenOff -> {
                    val start = openSessionStart
                    if (start != null) {
                        val duration = (event.atEpochMs - start).coerceAtLeast(0L)
                        screenOnDurationMs += duration
                        if (duration <= burstThresholdMs) interactionBurstCount++
                        openSessionStart = null
                    }
                }
                is ScreenEvent.UserPresent -> Unit
            }
        }
        // A session still open at window end counts up to `now`.
        openSessionStart?.let { start -> screenOnDurationMs += (nowEpochMs - start).coerceAtLeast(0L) }

        val unlockTimestamps = relevant.filterIsInstance<ScreenEvent.UserPresent>().map { it.atEpochMs }
        val gaps = unlockTimestamps.zipWithNext { a, b -> b - a }
        val averageTimeBetweenUnlocksMs = if (gaps.isNotEmpty()) gaps.average().toLong() else null
        val rapidUnlockCount = gaps.count { it <= rapidUnlockThresholdMs }

        val windowMinutes = windowMs / 60_000.0
        val sessionInteractionRatePerMinute = if (windowMinutes > 0) screenOnSessionCount / windowMinutes else 0.0

        return ScreenInteractionSummary(
            windowStartEpochMs = windowStart,
            windowEndEpochMs = nowEpochMs,
            screenOnDurationMs = screenOnDurationMs,
            unlockCount = unlockTimestamps.size,
            averageTimeBetweenUnlocksMs = averageTimeBetweenUnlocksMs,
            rapidUnlockCount = rapidUnlockCount,
            interactionBurstCount = interactionBurstCount,
            sessionInteractionRatePerMinute = sessionInteractionRatePerMinute,
            isLateNightUsage = relevant.any { isLateNight(it.atEpochMs) },
        )
    }

    private fun isLateNight(epochMs: Long): Boolean {
        val hour = Instant.ofEpochMilli(epochMs).atZone(zoneId).hour
        return if (lateNightStartHour <= lateNightEndHour) {
            hour in lateNightStartHour until lateNightEndHour
        } else {
            hour >= lateNightStartHour || hour < lateNightEndHour
        }
    }

    companion object {
        const val DEFAULT_WINDOW_MS = 15 * 60 * 1000L
        const val DEFAULT_RAPID_UNLOCK_THRESHOLD_MS = 30_000L
        const val DEFAULT_BURST_THRESHOLD_MS = 10_000L
        const val DEFAULT_LATE_NIGHT_START_HOUR = 23
        const val DEFAULT_LATE_NIGHT_END_HOUR = 5
    }
}
