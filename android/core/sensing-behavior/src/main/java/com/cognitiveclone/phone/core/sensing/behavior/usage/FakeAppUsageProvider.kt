package com.cognitiveclone.phone.core.sensing.behavior.usage

import com.cognitiveclone.phone.core.model.domain.AppCategory
import com.cognitiveclone.phone.core.model.domain.AppUsageSummary
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Deterministic, fully scriptable [AppUsageProvider] for tests and demo
 * mode. Tests instantiate this directly (not through Hilt) and drive it
 * with [emit].
 */
class FakeAppUsageProvider(
    initial: AppUsageSummary = DEFAULT_SUMMARY,
) : AppUsageProvider {

    private val _summary = MutableStateFlow(initial)
    override val summary: Flow<AppUsageSummary> = _summary.asStateFlow()

    /** Publishes [value] immediately to any current/future collector. */
    fun emit(value: AppUsageSummary) {
        _summary.value = value
    }

    companion object {
        val DEFAULT_SUMMARY = AppUsageSummary(
            windowStartEpochMs = 0L,
            windowEndEpochMs = 0L,
            foregroundDurationMs = 0L,
            foregroundTransitionCount = 0,
            distinctAppCount = 0,
            rapidSwitchingRatePerMinute = 0.0,
            dominantCategory = AppCategory.OTHER,
            productivityDurationMs = 0L,
            communicationDurationMs = 0L,
            socialDurationMs = 0L,
            entertainmentDurationMs = 0L,
            otherDurationMs = 0L,
            topPackages = emptyList(),
        )
    }
}
