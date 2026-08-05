package com.cognitiveclone.phone.core.model.domain

/** Module 10's four rolling-window granularities, computed in parallel from the same ingested samples. */
enum class FeatureWindow {
    FIVE_MINUTES,
    FIFTEEN_MINUTES,
    SIXTY_MINUTES,
    SESSION,
}

/**
 * Module 10 — derived cognitive-context features for one rolling window,
 * computed on-device from Modules 2-7's sensing summaries. Every `*Score`
 * field is normalized to `0.0..1.0` (documented per-formula in
 * `core/features`'s `CognitiveFeatureAggregator`) except where noted.
 *
 * These are heuristic, locally-computed indicators of phone-usage
 * *patterns* -- not a diagnosis, not a validated psychological instrument,
 * and not comparable across users. See `docs/privacy-and-limitations.md`.
 * The laptop's own ML models (trained targets: overload/fatigue/focus-
 * decline) are the actual cognitive-state estimate; these phone-side
 * scores are simply the `signal_type`/`value` pairs fed into that
 * pipeline as `LiveSignalEvent`s, exactly like every other device's
 * signals.
 */
data class FeatureWindowScores(
    val windowLabel: FeatureWindow,
    val windowStartEpochMs: Long,
    val windowEndEpochMs: Long,
    val interruptionScore: Double,
    val notificationLoadScore: Double,
    val appSwitchingScore: Double,
    val phoneEngagementScore: Double,
    val mobilityScore: Double,
    val stationaryDurationScore: Double,
    val interactionBurstScore: Double,
    val contextChangeFrequencyScore: Double,
    val isLateNightUsage: Boolean,
    val recoveryResponseScore: Double?,
    val interventionCompletionRate: Double?,
    val checkInAgreementScore: Double?,
)
