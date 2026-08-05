package com.cognitiveclone.phone.core.sensing.behavior.activity

import com.cognitiveclone.phone.core.model.domain.ActivityType
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class MobilityWindowTrackerTest {

    @Test
    fun `summarize with no transitions returns the unknown default`() {
        val tracker = MobilityWindowTracker(windowMs = 900_000L)

        val summary = tracker.summarize(nowEpochMs = 1_000_000L)

        assertEquals(ActivityType.UNKNOWN, summary.current.activityType)
        assertEquals(0, summary.stepCountDelta)
        assertEquals(0L, summary.stationaryDurationMs)
        assertEquals(0L, summary.movementDurationMs)
    }

    @Test
    fun `still then walking splits stationary and movement duration correctly`() {
        val tracker = MobilityWindowTracker(windowMs = 600_000L)
        tracker.recordTransition(ActivityType.STILL, 0L)
        tracker.recordTransition(ActivityType.WALKING, 200_000L)

        val summary = tracker.summarize(nowEpochMs = 600_000L)

        assertEquals(200_000L, summary.stationaryDurationMs)
        assertEquals(400_000L, summary.movementDurationMs)
        assertEquals(ActivityType.WALKING, summary.current.activityType)
        assertTrue("expected a positive step estimate for 400s of walking", summary.stepCountDelta > 0)
    }

    @Test
    fun `duration before the window start is clipped out`() {
        val tracker = MobilityWindowTracker(windowMs = 100_000L)
        tracker.recordTransition(ActivityType.STILL, 0L)
        tracker.recordTransition(ActivityType.IN_VEHICLE, 50_000L)

        // window is [400_000, 500_000): the IN_VEHICLE segment covers
        // [50_000, now), so only the in-window slice [400_000, 500_000)
        // should count towards movementDurationMs.
        val summary = tracker.summarize(nowEpochMs = 500_000L)

        assertEquals(100_000L, summary.movementDurationMs)
        assertEquals(0L, summary.stationaryDurationMs)
        assertEquals(ActivityType.IN_VEHICLE, summary.current.activityType)
    }

    @Test
    fun `cycling and in-vehicle count as movement but contribute no step estimate`() {
        val tracker = MobilityWindowTracker(windowMs = 600_000L)
        tracker.recordTransition(ActivityType.CYCLING, 0L)

        val summary = tracker.summarize(nowEpochMs = 300_000L)

        assertEquals(300_000L, summary.movementDurationMs)
        assertEquals(0, summary.stepCountDelta)
    }
}
