package com.cognitiveclone.phone.core.sensing.behavior.activity

import com.cognitiveclone.phone.core.model.domain.ActivitySnapshot
import com.cognitiveclone.phone.core.model.domain.ActivityType
import com.cognitiveclone.phone.core.model.domain.MobilitySummary
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Deterministic, fully scriptable [ActivityProvider] for tests and demo
 * mode. Tests instantiate this directly (not through Hilt -- see
 * `SensingBehaviorModule`, which only binds [RealActivityProvider] in
 * production) and drive it with [emit].
 */
class FakeActivityProvider(
    initial: MobilitySummary = DEFAULT_SUMMARY,
) : ActivityProvider {

    private val _mobilitySummary = MutableStateFlow(initial)
    override val mobilitySummary: Flow<MobilitySummary> = _mobilitySummary.asStateFlow()

    /** Publishes [value] immediately to any current/future collector. */
    fun emit(value: MobilitySummary) {
        _mobilitySummary.value = value
    }

    /**
     * Demo-mode helper: suspends forever, cycling the published summary
     * through STILL -> WALKING -> STILL every [stepIntervalMs] so a demo
     * build has a plausible-looking mobility signal without touching real
     * sensors. Call this from a coroutine scope the caller controls (e.g.
     * a demo-mode ViewModel's `viewModelScope`); cancelling that scope
     * stops it. Never started automatically, and never wired via Hilt.
     */
    suspend fun startSyntheticDemoPattern(stepIntervalMs: Long = DEFAULT_DEMO_STEP_INTERVAL_MS) {
        val pattern = listOf(ActivityType.STILL, ActivityType.WALKING, ActivityType.STILL)
        var index = 0
        while (true) {
            val now = System.currentTimeMillis()
            val type = pattern[index % pattern.size]
            emit(
                MobilitySummary(
                    windowStartEpochMs = now - DEFAULT_WINDOW_MS,
                    windowEndEpochMs = now,
                    current = ActivitySnapshot(
                        activityType = type,
                        confidencePercent = DEMO_CONFIDENCE_PERCENT,
                        startedAtEpochMs = now,
                        currentDurationMs = 0L,
                    ),
                    stepCountDelta = if (type == ActivityType.WALKING) DEMO_STEPS_PER_CYCLE else 0,
                    stationaryDurationMs = if (type == ActivityType.STILL) stepIntervalMs else 0L,
                    movementDurationMs = if (type == ActivityType.WALKING) stepIntervalMs else 0L,
                ),
            )
            index++
            delay(stepIntervalMs)
        }
    }

    companion object {
        private const val DEFAULT_WINDOW_MS = 15 * 60 * 1000L
        private const val DEFAULT_DEMO_STEP_INTERVAL_MS = 60_000L
        private const val DEMO_STEPS_PER_CYCLE = 80
        private const val DEMO_CONFIDENCE_PERCENT = 90

        val DEFAULT_SUMMARY = MobilitySummary(
            windowStartEpochMs = 0L,
            windowEndEpochMs = 0L,
            current = ActivitySnapshot(
                activityType = ActivityType.UNKNOWN,
                confidencePercent = 0,
                startedAtEpochMs = 0L,
                currentDurationMs = 0L,
            ),
            stepCountDelta = 0,
            stationaryDurationMs = 0L,
            movementDurationMs = 0L,
        )
    }
}
