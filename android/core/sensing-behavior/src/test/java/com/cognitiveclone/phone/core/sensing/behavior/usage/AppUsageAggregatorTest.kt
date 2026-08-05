package com.cognitiveclone.phone.core.sensing.behavior.usage

import com.cognitiveclone.phone.core.model.domain.AppCategory
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AppUsageAggregatorTest {

    private val aggregator = AppUsageAggregator()

    @Test
    fun `sums durations into the five category buckets`() {
        val entries = listOf(
            AppUsageAggregator.AppUsageEntry("com.a", AppCategory.PRODUCTIVITY, 60_000L, 2),
            AppUsageAggregator.AppUsageEntry("com.b", AppCategory.SOCIAL, 120_000L, 5),
            AppUsageAggregator.AppUsageEntry("com.c", AppCategory.ENTERTAINMENT, 30_000L, 1),
        )

        val summary = aggregator.summarize(0L, 600_000L, entries, packageLevelDiagnosticsEnabled = false)

        assertEquals(60_000L, summary.productivityDurationMs)
        assertEquals(120_000L, summary.socialDurationMs)
        assertEquals(30_000L, summary.entertainmentDurationMs)
        assertEquals(0L, summary.communicationDurationMs)
        assertEquals(0L, summary.otherDurationMs)
        assertEquals(210_000L, summary.foregroundDurationMs)
        assertEquals(8, summary.foregroundTransitionCount)
        assertEquals(3, summary.distinctAppCount)
    }

    @Test
    fun `picks the category with the largest total duration as dominant`() {
        val entries = listOf(
            AppUsageAggregator.AppUsageEntry("com.a", AppCategory.PRODUCTIVITY, 10_000L, 1),
            AppUsageAggregator.AppUsageEntry("com.b", AppCategory.SOCIAL, 500_000L, 1),
        )

        val summary = aggregator.summarize(0L, 600_000L, entries, packageLevelDiagnosticsEnabled = false)

        assertEquals(AppCategory.SOCIAL, summary.dominantCategory)
    }

    @Test
    fun `topPackages stays empty when the diagnostics flag is false even with usage data present`() {
        val entries = listOf(
            AppUsageAggregator.AppUsageEntry("com.a", AppCategory.PRODUCTIVITY, 10_000L, 1),
        )

        val summary = aggregator.summarize(0L, 600_000L, entries, packageLevelDiagnosticsEnabled = false)

        assertTrue(summary.topPackages.isEmpty())
    }

    @Test
    fun `topPackages is populated, most-used first, when diagnostics flag is true`() {
        val entries = listOf(
            AppUsageAggregator.AppUsageEntry("com.small", AppCategory.OTHER, 1_000L, 1),
            AppUsageAggregator.AppUsageEntry("com.big", AppCategory.OTHER, 100_000L, 1),
        )

        val summary = aggregator.summarize(0L, 600_000L, entries, packageLevelDiagnosticsEnabled = true)

        assertEquals(listOf("com.big", "com.small"), summary.topPackages)
    }

    @Test
    fun `empty entries returns a zeroed idle summary`() {
        val summary = aggregator.summarize(0L, 600_000L, emptyList(), packageLevelDiagnosticsEnabled = true)

        assertEquals(0, summary.distinctAppCount)
        assertEquals(AppCategory.OTHER, summary.dominantCategory)
        assertTrue(summary.topPackages.isEmpty())
    }

    @Test
    fun `rapid switching rate is transitions per minute over the window`() {
        val entries = listOf(
            AppUsageAggregator.AppUsageEntry("com.a", AppCategory.OTHER, 10_000L, 10),
        )

        // 5-minute window, 10 transitions -> 2 per minute.
        val summary = aggregator.summarize(0L, 300_000L, entries, packageLevelDiagnosticsEnabled = false)

        assertEquals(2.0, summary.rapidSwitchingRatePerMinute, 0.0001)
    }
}
