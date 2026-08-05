package com.cognitiveclone.phone.core.features

import com.cognitiveclone.phone.core.model.domain.AppCategory
import com.cognitiveclone.phone.core.model.domain.AppUsageSummary
import com.cognitiveclone.phone.core.model.domain.ActivityType
import com.cognitiveclone.phone.core.model.domain.FeatureWindow
import com.cognitiveclone.phone.core.model.domain.FeatureWindowScores
import com.cognitiveclone.phone.core.model.domain.MobilitySummary
import com.cognitiveclone.phone.core.model.domain.NotificationLoadSummary
import com.cognitiveclone.phone.core.model.domain.ScreenInteractionSummary
import com.cognitiveclone.phone.core.model.domain.SemanticLocationSnapshot
import com.cognitiveclone.phone.core.model.domain.SemanticPlaceType
import com.cognitiveclone.phone.core.model.protocol.CommandAckStatus

/** Normalization constants for the rate-based scores below. Values above these are clamped to 1.0 -- picked as generous-but-finite ceilings, not measured thresholds; tune here if the demo shows scores pinned at 1.0 too easily/rarely. */
object FeatureThresholds {
    const val MAX_APP_SWITCHES_PER_MINUTE = 3.0
    const val MAX_INTERACTION_BURSTS_PER_MINUTE = 1.5
    const val MAX_CONTEXT_CHANGES_PER_MINUTE = 0.5
    const val MAX_CHECK_IN_HISTORY = 50
    const val MAX_INTERVENTION_HISTORY = 50
}

private fun clamp01(x: Double): Double = x.coerceIn(0.0, 1.0)

internal data class InterventionOutcome(
    val startedAtEpochMs: Long,
    val completedAtEpochMs: Long?,
    val status: CommandAckStatus,
    val preInterruptionScore: Double?,
    val postInterruptionScore: Double?,
)

internal data class CheckInSample(val timestampEpochMs: Long, val overloadLevel: Int)

/**
 * Module 10. Ingests Modules 2-7's sensing summaries as they arrive and
 * computes normalized [FeatureWindowScores] for each of the four rolling
 * windows on demand ([computeScores]/[computeAll]). One instance per
 * session -- construct with the session's start time and keep it alive
 * for the session's duration; there is no persistence here, this is a
 * pure in-memory rolling computation (the underlying summaries it's built
 * from are what gets persisted/sent, via the existing event queue).
 *
 * Every formula is documented inline at its call site in [computeScores]
 * below. These are heuristic pattern indicators, not a validated
 * psychological or medical measurement -- see [FeatureWindowScores]'s doc
 * comment.
 */
class CognitiveFeatureAggregator(private val sessionStartEpochMs: Long) {

    private val windowDurationsMs: Map<FeatureWindow, Long?> = mapOf(
        FeatureWindow.FIVE_MINUTES to 5 * 60_000L,
        FeatureWindow.FIFTEEN_MINUTES to 15 * 60_000L,
        FeatureWindow.SIXTY_MINUTES to 60 * 60_000L,
        FeatureWindow.SESSION to null,
    )

    private fun newWindowSet(): Map<FeatureWindow, RollingWindow> =
        windowDurationsMs.mapValues { (_, duration) -> RollingWindow(duration) }

    // One RollingWindow per (metric, FeatureWindow) so every granularity is always up to date.
    private val notificationBurst = newWindowSet()
    private val appSwitchRatePerMinute = newWindowSet()
    private val screenOnRatio = newWindowSet()
    private val interactionBurstCounts = newWindowSet()
    private val movementFraction = newWindowSet()
    private val stationaryDurationMs = newWindowSet()
    private val contextChangeEvents = newWindowSet()

    private var lastActivityType: ActivityType? = null
    private var lastDominantCategory: AppCategory? = null
    private var lastPlaceType: SemanticPlaceType? = null
    private var lastLateNightUsage: Boolean = false

    private val interventionHistory = ArrayDeque<InterventionOutcome>()
    private val checkInHistory = ArrayDeque<CheckInSample>()

    // ---- ingestion ----------------------------------------------------------

    fun ingestMobility(nowEpochMs: Long, summary: MobilitySummary) {
        val moving = summary.movementDurationMs.toDouble()
        val stationary = summary.stationaryDurationMs.toDouble()
        val total = moving + stationary
        val movingFraction = if (total > 0.0) moving / total else 0.0
        forEachWindow { movementFraction.getValue(it).add(nowEpochMs, movingFraction) }
        forEachWindow { stationaryDurationMs.getValue(it).add(nowEpochMs, stationary) }
        if (summary.current.activityType != lastActivityType) {
            forEachWindow { contextChangeEvents.getValue(it).add(nowEpochMs, 1.0) }
            lastActivityType = summary.current.activityType
        }
    }

    fun ingestScreenInteraction(nowEpochMs: Long, summary: ScreenInteractionSummary) {
        val span = summary.windowEndEpochMs - summary.windowStartEpochMs
        val ratio = if (span > 0) clamp01(summary.screenOnDurationMs.toDouble() / span) else 0.0
        forEachWindow { screenOnRatio.getValue(it).add(nowEpochMs, ratio) }
        forEachWindow { interactionBurstCounts.getValue(it).add(nowEpochMs, summary.interactionBurstCount.toDouble()) }
        lastLateNightUsage = summary.isLateNightUsage
    }

    fun ingestAppUsage(nowEpochMs: Long, summary: AppUsageSummary) {
        forEachWindow { appSwitchRatePerMinute.getValue(it).add(nowEpochMs, summary.rapidSwitchingRatePerMinute) }
        if (summary.dominantCategory != lastDominantCategory) {
            forEachWindow { contextChangeEvents.getValue(it).add(nowEpochMs, 1.0) }
            lastDominantCategory = summary.dominantCategory
        }
    }

    fun ingestNotificationLoad(nowEpochMs: Long, summary: NotificationLoadSummary) {
        forEachWindow { notificationBurst.getValue(it).add(nowEpochMs, clamp01(summary.burstScore)) }
    }

    fun ingestSemanticLocation(nowEpochMs: Long, snapshot: SemanticLocationSnapshot) {
        if (snapshot.place.type != lastPlaceType) {
            forEachWindow { contextChangeEvents.getValue(it).add(nowEpochMs, 1.0) }
            lastPlaceType = snapshot.place.type
        }
    }

    /** Call when a command dispatch (e.g. START_BREATHING) is received, before it's acted on. */
    fun recordInterventionStarted(nowEpochMs: Long, precedingInterruptionScore: Double) {
        interventionHistory.addLast(
            InterventionOutcome(nowEpochMs, null, CommandAckStatus.STARTED, precedingInterruptionScore, null),
        )
        trimInterventionHistory()
    }

    /** Call when the intervention reaches a terminal status (COMPLETED/CANCELLED/FAILED/TIMED_OUT). */
    fun recordInterventionOutcome(nowEpochMs: Long, status: CommandAckStatus, followingInterruptionScore: Double?) {
        val pending = interventionHistory.lastOrNull { it.completedAtEpochMs == null }
        if (pending != null) {
            interventionHistory.remove(pending)
            interventionHistory.addLast(
                pending.copy(completedAtEpochMs = nowEpochMs, status = status, postInterruptionScore = followingInterruptionScore),
            )
        }
        trimInterventionHistory()
    }

    /**
     * `overloadLevel`: 0 = calm, 1 = manageable, 2 = overwhelmed (Module 8's
     * three Overload options). Feeds [FeatureWindowScores.checkInAgreementScore]
     * -- see that computation's doc comment for what "agreement" means here.
     */
    fun recordCheckIn(nowEpochMs: Long, overloadLevel: Int) {
        checkInHistory.addLast(CheckInSample(nowEpochMs, overloadLevel.coerceIn(0, 2)))
        while (checkInHistory.size > FeatureThresholds.MAX_CHECK_IN_HISTORY) checkInHistory.removeFirst()
    }

    private fun trimInterventionHistory() {
        while (interventionHistory.size > FeatureThresholds.MAX_INTERVENTION_HISTORY) interventionHistory.removeFirst()
    }

    private inline fun forEachWindow(action: (FeatureWindow) -> Unit) {
        FeatureWindow.entries.forEach(action)
    }

    // ---- scoring --------------------------------------------------------------

    fun computeAll(nowEpochMs: Long): Map<FeatureWindow, FeatureWindowScores> =
        FeatureWindow.entries.associateWith { computeScores(nowEpochMs, it) }

    fun computeScores(nowEpochMs: Long, window: FeatureWindow): FeatureWindowScores {
        val durationMs = windowDurationsMs[window] ?: (nowEpochMs - sessionStartEpochMs).coerceAtLeast(1L)
        val windowStart = nowEpochMs - durationMs

        // Notification-load score: direct passthrough of the sensing layer's
        // already-normalized burst score, averaged over the window.
        val notificationLoadScore = clamp01(notificationBurst.getValue(window).mean(nowEpochMs) ?: 0.0)

        // App-switching score: average reported switch rate, normalized
        // against a generous ceiling (MAX_APP_SWITCHES_PER_MINUTE).
        val appSwitchingScore = clamp01(
            (appSwitchRatePerMinute.getValue(window).mean(nowEpochMs) ?: 0.0) / FeatureThresholds.MAX_APP_SWITCHES_PER_MINUTE,
        )

        // Interaction-burst score: total bursts observed in the window,
        // normalized to a per-minute rate against a generous ceiling.
        val interactionBurstScore = clamp01(
            interactionBurstCounts.getValue(window).sumPerMinute(nowEpochMs) / FeatureThresholds.MAX_INTERACTION_BURSTS_PER_MINUTE,
        )

        // Phone-engagement score: 60% how much of the window the screen was
        // on, 40% interaction-burst intensity -- screen-on alone doesn't
        // distinguish "actively engaged" from "screen on but idle", bursts do.
        val screenOnFraction = screenOnRatio.getValue(window).mean(nowEpochMs) ?: 0.0
        val phoneEngagementScore = clamp01(0.6 * screenOnFraction + 0.4 * interactionBurstScore)

        // Mobility score: average fraction of each mobility-summary tick
        // spent moving vs. stationary.
        val mobilityScore = clamp01(movementFraction.getValue(window).mean(nowEpochMs) ?: 0.0)

        // Stationary-duration score: total accumulated stationary
        // milliseconds across ticks, as a fraction of the *whole feature
        // window's* duration -- distinct from mobilityScore (a per-tick
        // ratio): this reflects absolute time, so sparse mobility data
        // yields a low score here even if every observed tick was stationary.
        val stationaryDurationScore = clamp01(
            stationaryDurationMs.getValue(window).sum(nowEpochMs) / durationMs.toDouble(),
        )

        // Context-change frequency: activity-type, dominant-app-category, and
        // semantic-place changes all count as one "context change" event
        // each; normalized to a per-minute rate against a generous ceiling.
        val contextChangeFrequencyScore = clamp01(
            contextChangeEvents.getValue(window).sumPerMinute(nowEpochMs) / FeatureThresholds.MAX_CONTEXT_CHANGES_PER_MINUTE,
        )

        // Interruption score: weighted blend of the three signals most
        // directly tied to being interrupted -- notifications dominate
        // (0.5), rapid app-switching next (0.3, often a *symptom* of having
        // been interrupted), interaction bursts last (0.2, weaker signal on
        // its own since bursts also happen during focused use).
        val interruptionScore = clamp01(
            0.5 * notificationLoadScore + 0.3 * appSwitchingScore + 0.2 * interactionBurstScore,
        )

        return FeatureWindowScores(
            windowLabel = window,
            windowStartEpochMs = windowStart,
            windowEndEpochMs = nowEpochMs,
            interruptionScore = interruptionScore,
            notificationLoadScore = notificationLoadScore,
            appSwitchingScore = appSwitchingScore,
            phoneEngagementScore = phoneEngagementScore,
            mobilityScore = mobilityScore,
            stationaryDurationScore = stationaryDurationScore,
            interactionBurstScore = interactionBurstScore,
            contextChangeFrequencyScore = contextChangeFrequencyScore,
            isLateNightUsage = lastLateNightUsage,
            recoveryResponseScore = computeRecoveryResponseScore(nowEpochMs, window),
            interventionCompletionRate = computeInterventionCompletionRate(nowEpochMs, window),
            checkInAgreementScore = computeCheckInAgreementScore(nowEpochMs, window),
        )
    }

    private fun interventionsWithin(nowEpochMs: Long, window: FeatureWindow): List<InterventionOutcome> {
        val duration = windowDurationsMs[window] ?: (nowEpochMs - sessionStartEpochMs)
        val cutoff = nowEpochMs - duration
        return interventionHistory.filter { it.startedAtEpochMs >= cutoff }
    }

    /** Fraction of interventions in the window that reached COMPLETED (vs. CANCELLED/FAILED/TIMED_OUT); null if none finished yet. */
    private fun computeInterventionCompletionRate(nowEpochMs: Long, window: FeatureWindow): Double? {
        val finished = interventionsWithin(nowEpochMs, window).filter { it.completedAtEpochMs != null }
        if (finished.isEmpty()) return null
        val completed = finished.count { it.status == CommandAckStatus.COMPLETED }
        return completed.toDouble() / finished.size
    }

    /**
     * Mean, over completed interventions in the window, of
     * `1 - (postInterruptionScore / preInterruptionScore)` clamped to
     * `0..1`: how much the interruption score dropped afterward. `1.0` =
     * fully recovered, `0.0` = no improvement (or got worse). Null if no
     * completed intervention in the window has both a pre- and
     * post-score recorded.
     */
    private fun computeRecoveryResponseScore(nowEpochMs: Long, window: FeatureWindow): Double? {
        val entries = interventionsWithin(nowEpochMs, window).filter {
            it.status == CommandAckStatus.COMPLETED && it.preInterruptionScore != null && it.postInterruptionScore != null
        }
        if (entries.isEmpty()) return null
        return entries.map { clamp01(1.0 - (it.postInterruptionScore!! / it.preInterruptionScore!!.coerceAtLeast(0.0001))) }.average()
    }

    /**
     * Fraction of consecutive check-in pairs in the window where the
     * self-reported overload level did not *increase*. This is a
     * self-consistency measure, not literal agreement with a system
     * prediction: the phone has no on-device cognitive-state model of its
     * own to compare against (that lives in the laptop's ML pipeline) --
     * "agreement" here means the user's own reports aren't trending worse
     * check-in over check-in. Null with fewer than two check-ins in the
     * window.
     */
    private fun computeCheckInAgreementScore(nowEpochMs: Long, window: FeatureWindow): Double? {
        val duration = windowDurationsMs[window] ?: (nowEpochMs - sessionStartEpochMs)
        val cutoff = nowEpochMs - duration
        val entries = checkInHistory.filter { it.timestampEpochMs >= cutoff }
        if (entries.size < 2) return null
        var stable = 0
        for (i in 1 until entries.size) {
            if (entries[i].overloadLevel <= entries[i - 1].overloadLevel) stable++
        }
        return stable.toDouble() / (entries.size - 1)
    }
}
