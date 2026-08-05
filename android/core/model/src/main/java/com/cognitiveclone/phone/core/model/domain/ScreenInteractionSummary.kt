package com.cognitiveclone.phone.core.model.domain

/**
 * Rolling-window screen/unlock rhythm summary (Module 3). Built from
 * `ACTION_SCREEN_ON`/`ACTION_SCREEN_OFF`/`ACTION_USER_PRESENT` broadcasts --
 * no special permission required. Aggregated locally; individual
 * screen-on/off events are never sent upstream, only this summary.
 */
data class ScreenInteractionSummary(
    val windowStartEpochMs: Long,
    val windowEndEpochMs: Long,
    val screenOnDurationMs: Long,
    val unlockCount: Int,
    val averageTimeBetweenUnlocksMs: Long?,
    val rapidUnlockCount: Int,
    val interactionBurstCount: Int,
    val sessionInteractionRatePerMinute: Double,
    val isLateNightUsage: Boolean,
)
