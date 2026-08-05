package com.cognitiveclone.phone.core.features

import com.cognitiveclone.phone.core.model.domain.ActivitySnapshot
import com.cognitiveclone.phone.core.model.domain.ActivityType
import com.cognitiveclone.phone.core.model.domain.AppCategory
import com.cognitiveclone.phone.core.model.domain.AppUsageSummary
import com.cognitiveclone.phone.core.model.domain.FeatureWindow
import com.cognitiveclone.phone.core.model.domain.MobilitySummary
import com.cognitiveclone.phone.core.model.domain.NotificationLoadLevel
import com.cognitiveclone.phone.core.model.domain.NotificationLoadSummary
import com.cognitiveclone.phone.core.model.domain.ScreenInteractionSummary
import com.cognitiveclone.phone.core.model.domain.SemanticLocationSnapshot
import com.cognitiveclone.phone.core.model.domain.SemanticPlace
import com.cognitiveclone.phone.core.model.domain.SemanticPlaceType
import com.cognitiveclone.phone.core.model.protocol.CommandAckStatus
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class CognitiveFeatureAggregatorTest {

    private val sessionStart = 0L

    private fun mobility(now: Long, movingMs: Long, stationaryMs: Long, activity: ActivityType = ActivityType.WALKING) =
        MobilitySummary(
            windowStartEpochMs = now - 60_000L,
            windowEndEpochMs = now,
            current = ActivitySnapshot(activity, 90, now - 60_000L, 60_000L),
            stepCountDelta = 0,
            stationaryDurationMs = stationaryMs,
            movementDurationMs = movingMs,
        )

    private fun screenInteraction(now: Long, screenOnMs: Long, bursts: Int, lateNight: Boolean = false) =
        ScreenInteractionSummary(
            windowStartEpochMs = now - 60_000L,
            windowEndEpochMs = now,
            screenOnDurationMs = screenOnMs,
            unlockCount = 1,
            averageTimeBetweenUnlocksMs = null,
            rapidUnlockCount = 0,
            interactionBurstCount = bursts,
            sessionInteractionRatePerMinute = 1.0,
            isLateNightUsage = lateNight,
        )

    private fun appUsage(now: Long, switchRatePerMinute: Double, category: AppCategory = AppCategory.PRODUCTIVITY) =
        AppUsageSummary(
            windowStartEpochMs = now - 60_000L,
            windowEndEpochMs = now,
            foregroundDurationMs = 60_000L,
            foregroundTransitionCount = 1,
            distinctAppCount = 1,
            rapidSwitchingRatePerMinute = switchRatePerMinute,
            dominantCategory = category,
            productivityDurationMs = 0L,
            communicationDurationMs = 0L,
            socialDurationMs = 0L,
            entertainmentDurationMs = 0L,
            otherDurationMs = 0L,
        )

    private fun notificationLoad(now: Long, burstScore: Double) =
        NotificationLoadSummary(
            windowStartEpochMs = now - 60_000L,
            windowEndEpochMs = now,
            postedCount = 1,
            removedCount = 0,
            ratePerMinute = 1.0,
            burstScore = burstScore,
            loadLevel = NotificationLoadLevel.MODERATE,
            categoryCounts = emptyMap(),
            approximateDismissalRate = null,
            averageTimeToRemovalMs = null,
        )

    private fun place(now: Long, type: SemanticPlaceType) =
        SemanticLocationSnapshot(SemanticPlace(type, type.name), 90, now)

    @Test
    fun `notification load score passes through the mean burst score`() {
        val agg = CognitiveFeatureAggregator(sessionStart)
        agg.ingestNotificationLoad(1_000L, notificationLoad(1_000L, burstScore = 0.7))

        val scores = agg.computeScores(2_000L, FeatureWindow.FIVE_MINUTES)
        assertEquals(0.7, scores.notificationLoadScore, 0.0001)
    }

    @Test
    fun `app switching score is normalized against the max-switches ceiling and clamps at 1`() {
        val agg = CognitiveFeatureAggregator(sessionStart)
        // Ceiling is 3.0/min; report 6.0/min, expect clamp to 1.0.
        agg.ingestAppUsage(1_000L, appUsage(1_000L, switchRatePerMinute = 6.0))

        val scores = agg.computeScores(2_000L, FeatureWindow.FIVE_MINUTES)
        assertEquals(1.0, scores.appSwitchingScore, 0.0001)
    }

    @Test
    fun `mobility score reflects the moving fraction of ingested ticks`() {
        val agg = CognitiveFeatureAggregator(sessionStart)
        agg.ingestMobility(1_000L, mobility(1_000L, movingMs = 30_000L, stationaryMs = 30_000L))

        val scores = agg.computeScores(2_000L, FeatureWindow.FIVE_MINUTES)
        assertEquals(0.5, scores.mobilityScore, 0.0001)
    }

    @Test
    fun `stationary duration score reflects absolute time within the whole feature window, not just the tick ratio`() {
        val agg = CognitiveFeatureAggregator(sessionStart)
        val fiveMinutesMs = 5 * 60_000L
        // One fully-stationary tick (moving=0, stationary=60s) -> mobilityScore (a per-tick
        // ratio) is 0.0, while stationaryDurationScore expresses that same 60s as a fraction
        // of the whole 5-minute (300s) feature window -> 60/300 = 0.2. Different denominators,
        // deliberately distinct scores from the same underlying data.
        agg.ingestMobility(1_000L, mobility(1_000L, movingMs = 0L, stationaryMs = 60_000L))

        val scores = agg.computeScores(fiveMinutesMs, FeatureWindow.FIVE_MINUTES)
        assertEquals(0.0, scores.mobilityScore, 0.0001)
        assertEquals(0.2, scores.stationaryDurationScore, 0.0001)
    }

    @Test
    fun `interruption score is the documented weighted blend`() {
        val agg = CognitiveFeatureAggregator(sessionStart)
        agg.ingestNotificationLoad(1_000L, notificationLoad(1_000L, burstScore = 1.0))
        agg.ingestAppUsage(1_000L, appUsage(1_000L, switchRatePerMinute = FeatureThresholds.MAX_APP_SWITCHES_PER_MINUTE))
        agg.ingestScreenInteraction(1_000L, screenInteraction(1_000L, screenOnMs = 0L, bursts = 0))

        val scores = agg.computeScores(2_000L, FeatureWindow.FIVE_MINUTES)
        // notif=1.0*0.5 + switch=1.0*0.3 + burst=0.0*0.2 = 0.8
        assertEquals(0.8, scores.interruptionScore, 0.0001)
    }

    @Test
    fun `context changes increment on activity, category, and place transitions`() {
        val agg = CognitiveFeatureAggregator(sessionStart)
        agg.ingestMobility(1_000L, mobility(1_000L, 0L, 60_000L, ActivityType.STILL))
        agg.ingestMobility(2_000L, mobility(2_000L, 60_000L, 0L, ActivityType.WALKING)) // change #1
        agg.ingestAppUsage(3_000L, appUsage(3_000L, 0.0, AppCategory.PRODUCTIVITY))
        agg.ingestAppUsage(4_000L, appUsage(4_000L, 0.0, AppCategory.SOCIAL)) // change #2
        agg.ingestSemanticLocation(5_000L, place(5_000L, SemanticPlaceType.HOME))
        agg.ingestSemanticLocation(6_000L, place(6_000L, SemanticPlaceType.OFFICE)) // change #3

        // 3 changes inside a 5-minute (300s) window -> 3 / 5min = 0.6/min, ceiling 0.5/min -> clamps to 1.0.
        val scores = agg.computeScores(7_000L, FeatureWindow.FIVE_MINUTES)
        assertEquals(1.0, scores.contextChangeFrequencyScore, 0.0001)
    }

    @Test
    fun `late night usage reflects the most recently ingested screen-interaction summary`() {
        val agg = CognitiveFeatureAggregator(sessionStart)
        agg.ingestScreenInteraction(1_000L, screenInteraction(1_000L, 0L, 0, lateNight = true))

        assertTrue(agg.computeScores(2_000L, FeatureWindow.FIVE_MINUTES).isLateNightUsage)
    }

    @Test
    fun `intervention completion rate and recovery response are null until an intervention finishes`() {
        val agg = CognitiveFeatureAggregator(sessionStart)
        agg.recordInterventionStarted(1_000L, precedingInterruptionScore = 0.8)

        val scores = agg.computeScores(2_000L, FeatureWindow.FIVE_MINUTES)
        assertNull(scores.interventionCompletionRate)
        assertNull(scores.recoveryResponseScore)
    }

    @Test
    fun `completed intervention with lower post-score yields a positive recovery response`() {
        val agg = CognitiveFeatureAggregator(sessionStart)
        agg.recordInterventionStarted(1_000L, precedingInterruptionScore = 0.8)
        agg.recordInterventionOutcome(5_000L, CommandAckStatus.COMPLETED, followingInterruptionScore = 0.2)

        val scores = agg.computeScores(6_000L, FeatureWindow.FIVE_MINUTES)
        assertEquals(1.0, scores.interventionCompletionRate!!, 0.0001)
        assertEquals(0.75, scores.recoveryResponseScore!!, 0.0001) // 1 - 0.2/0.8
    }

    @Test
    fun `cancelled intervention counts against completion rate but is excluded from recovery response`() {
        val agg = CognitiveFeatureAggregator(sessionStart)
        agg.recordInterventionStarted(1_000L, precedingInterruptionScore = 0.5)
        agg.recordInterventionOutcome(2_000L, CommandAckStatus.CANCELLED, followingInterruptionScore = null)

        val scores = agg.computeScores(3_000L, FeatureWindow.FIVE_MINUTES)
        assertEquals(0.0, scores.interventionCompletionRate!!, 0.0001)
        assertNull(scores.recoveryResponseScore)
    }

    @Test
    fun `check-in agreement is null with fewer than two check-ins`() {
        val agg = CognitiveFeatureAggregator(sessionStart)
        agg.recordCheckIn(1_000L, overloadLevel = 1)

        assertNull(agg.computeScores(2_000L, FeatureWindow.FIVE_MINUTES).checkInAgreementScore)
    }

    @Test
    fun `check-in agreement counts non-worsening consecutive pairs`() {
        val agg = CognitiveFeatureAggregator(sessionStart)
        agg.recordCheckIn(1_000L, overloadLevel = 2) // overwhelmed
        agg.recordCheckIn(2_000L, overloadLevel = 1) // manageable -- improved, counts as stable
        agg.recordCheckIn(3_000L, overloadLevel = 2) // overwhelmed again -- worsened, does not count

        // pairs: (2->1) stable, (1->2) not stable => 1/2 = 0.5
        val scores = agg.computeScores(4_000L, FeatureWindow.FIVE_MINUTES)
        assertEquals(0.5, scores.checkInAgreementScore!!, 0.0001)
    }

    @Test
    fun `session window duration grows with elapsed time instead of being fixed`() {
        val agg = CognitiveFeatureAggregator(sessionStartEpochMs = 0L)
        agg.ingestNotificationLoad(30 * 60_000L, notificationLoad(30 * 60_000L, burstScore = 0.4))

        // 30 minutes into the session, the SESSION window must still see this sample
        // (a fixed 5-minute window would have pruned it long before).
        val sessionScores = agg.computeScores(31 * 60_000L, FeatureWindow.SESSION)
        assertEquals(0.4, sessionScores.notificationLoadScore, 0.0001)
        assertEquals(0L, sessionScores.windowStartEpochMs)
    }

    @Test
    fun `every score is clamped within 0 to 1`() {
        val agg = CognitiveFeatureAggregator(sessionStart)
        agg.ingestNotificationLoad(1_000L, notificationLoad(1_000L, burstScore = 5.0)) // deliberately out of range input
        agg.ingestAppUsage(1_000L, appUsage(1_000L, switchRatePerMinute = 999.0))

        val scores = agg.computeScores(2_000L, FeatureWindow.FIVE_MINUTES)
        for (value in listOf(
            scores.interruptionScore, scores.notificationLoadScore, scores.appSwitchingScore,
            scores.phoneEngagementScore, scores.mobilityScore, scores.stationaryDurationScore,
            scores.interactionBurstScore, scores.contextChangeFrequencyScore,
        )) {
            assertTrue("score $value out of range", value in 0.0..1.0)
        }
    }
}
