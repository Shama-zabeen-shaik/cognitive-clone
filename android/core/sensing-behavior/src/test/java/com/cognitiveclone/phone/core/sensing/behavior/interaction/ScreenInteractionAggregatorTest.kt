package com.cognitiveclone.phone.core.sensing.behavior.interaction

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDateTime
import java.time.ZoneOffset

class ScreenInteractionAggregatorTest {

    @Test
    fun `sums screen-on duration across sessions within the window`() {
        val aggregator = ScreenInteractionAggregator(windowMs = 3_600_000L, zoneId = ZoneOffset.UTC)
        aggregator.ingest(ScreenEvent.ScreenOn(0L))
        aggregator.ingest(ScreenEvent.ScreenOff(10_000L))
        aggregator.ingest(ScreenEvent.ScreenOn(20_000L))
        aggregator.ingest(ScreenEvent.ScreenOff(50_000L))

        val summary = aggregator.summarize(nowEpochMs = 60_000L)

        assertEquals(40_000L, summary.screenOnDurationMs)
    }

    @Test
    fun `a session still open at window end counts up to now`() {
        val aggregator = ScreenInteractionAggregator(windowMs = 3_600_000L, zoneId = ZoneOffset.UTC)
        aggregator.ingest(ScreenEvent.ScreenOn(0L))
        // no ScreenOff yet

        val summary = aggregator.summarize(nowEpochMs = 15_000L)

        assertEquals(15_000L, summary.screenOnDurationMs)
    }

    @Test
    fun `counts unlocks and detects rapid unlocks within the threshold`() {
        val aggregator = ScreenInteractionAggregator(
            windowMs = 3_600_000L,
            rapidUnlockThresholdMs = 30_000L,
            zoneId = ZoneOffset.UTC,
        )
        aggregator.ingest(ScreenEvent.UserPresent(0L))
        aggregator.ingest(ScreenEvent.UserPresent(10_000L)) // rapid: 10s after previous
        aggregator.ingest(ScreenEvent.UserPresent(200_000L)) // not rapid: 190s after previous

        val summary = aggregator.summarize(nowEpochMs = 300_000L)

        assertEquals(3, summary.unlockCount)
        assertEquals(1, summary.rapidUnlockCount)
        assertEquals(100_000L, summary.averageTimeBetweenUnlocksMs) // (10_000 + 190_000) / 2
    }

    @Test
    fun `averageTimeBetweenUnlocksMs is null when fewer than two unlocks occurred`() {
        val aggregator = ScreenInteractionAggregator(windowMs = 3_600_000L, zoneId = ZoneOffset.UTC)
        aggregator.ingest(ScreenEvent.UserPresent(0L))

        val summary = aggregator.summarize(nowEpochMs = 10_000L)

        assertEquals(null, summary.averageTimeBetweenUnlocksMs)
    }

    @Test
    fun `counts interaction bursts for short screen-on sessions only`() {
        val aggregator = ScreenInteractionAggregator(windowMs = 3_600_000L, burstThresholdMs = 10_000L, zoneId = ZoneOffset.UTC)
        aggregator.ingest(ScreenEvent.ScreenOn(0L))
        aggregator.ingest(ScreenEvent.ScreenOff(5_000L)) // burst: 5s
        aggregator.ingest(ScreenEvent.ScreenOn(10_000L))
        aggregator.ingest(ScreenEvent.ScreenOff(40_000L)) // not a burst: 30s

        val summary = aggregator.summarize(nowEpochMs = 50_000L)

        assertEquals(1, summary.interactionBurstCount)
    }

    @Test
    fun `flags late-night usage when an event falls in the configured hour window`() {
        val aggregator = ScreenInteractionAggregator(
            windowMs = 3_600_000L,
            lateNightStartHour = 23,
            lateNightEndHour = 5,
            zoneId = ZoneOffset.UTC,
        )
        val lateNightEpochMs = LocalDateTime.of(2026, 8, 4, 23, 30).toInstant(ZoneOffset.UTC).toEpochMilli()
        aggregator.ingest(ScreenEvent.ScreenOn(lateNightEpochMs))

        val summary = aggregator.summarize(nowEpochMs = lateNightEpochMs + 1_000L)

        assertTrue(summary.isLateNightUsage)
    }

    @Test
    fun `does not flag late-night usage for daytime events`() {
        val aggregator = ScreenInteractionAggregator(
            windowMs = 3_600_000L,
            lateNightStartHour = 23,
            lateNightEndHour = 5,
            zoneId = ZoneOffset.UTC,
        )
        val noonEpochMs = LocalDateTime.of(2026, 8, 4, 12, 0).toInstant(ZoneOffset.UTC).toEpochMilli()
        aggregator.ingest(ScreenEvent.ScreenOn(noonEpochMs))

        val summary = aggregator.summarize(nowEpochMs = noonEpochMs + 1_000L)

        assertFalse(summary.isLateNightUsage)
    }

    @Test
    fun `events outside the window are excluded from the summary`() {
        val aggregator = ScreenInteractionAggregator(windowMs = 100_000L, zoneId = ZoneOffset.UTC)
        aggregator.ingest(ScreenEvent.UserPresent(0L)) // will be outside the window once now advances

        val summary = aggregator.summarize(nowEpochMs = 500_000L)

        assertEquals(0, summary.unlockCount)
    }
}
