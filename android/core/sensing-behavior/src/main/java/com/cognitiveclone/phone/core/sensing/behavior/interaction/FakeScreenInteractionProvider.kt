package com.cognitiveclone.phone.core.sensing.behavior.interaction

import com.cognitiveclone.phone.core.model.domain.ScreenInteractionSummary
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Deterministic, fully scriptable [ScreenInteractionProvider] for tests and
 * demo mode. Tests instantiate this directly (not through Hilt) and drive
 * it with [emit].
 */
class FakeScreenInteractionProvider(
    initial: ScreenInteractionSummary = DEFAULT_SUMMARY,
) : ScreenInteractionProvider {

    private val _summary = MutableStateFlow(initial)
    override val summary: Flow<ScreenInteractionSummary> = _summary.asStateFlow()

    /** Publishes [value] immediately to any current/future collector. */
    fun emit(value: ScreenInteractionSummary) {
        _summary.value = value
    }

    companion object {
        val DEFAULT_SUMMARY = ScreenInteractionSummary(
            windowStartEpochMs = 0L,
            windowEndEpochMs = 0L,
            screenOnDurationMs = 0L,
            unlockCount = 0,
            averageTimeBetweenUnlocksMs = null,
            rapidUnlockCount = 0,
            interactionBurstCount = 0,
            sessionInteractionRatePerMinute = 0.0,
            isLateNightUsage = false,
        )
    }
}
