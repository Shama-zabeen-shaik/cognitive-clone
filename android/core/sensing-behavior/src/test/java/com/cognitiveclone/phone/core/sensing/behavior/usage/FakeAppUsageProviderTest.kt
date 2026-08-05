package com.cognitiveclone.phone.core.sensing.behavior.usage

import com.cognitiveclone.phone.core.model.domain.AppCategory
import com.cognitiveclone.phone.core.model.domain.AppUsageSummary
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class FakeAppUsageProviderTest {

    @Test
    fun `emits the default summary until a value is pushed`() = runTest {
        val provider = FakeAppUsageProvider()

        assertEquals(FakeAppUsageProvider.DEFAULT_SUMMARY, provider.summary.first())
    }

    @Test
    fun `emits exactly what is pushed via emit`() = runTest {
        val provider = FakeAppUsageProvider()
        val pushed = AppUsageSummary(
            windowStartEpochMs = 0L,
            windowEndEpochMs = 600_000L,
            foregroundDurationMs = 120_000L,
            foregroundTransitionCount = 6,
            distinctAppCount = 3,
            rapidSwitchingRatePerMinute = 0.6,
            dominantCategory = AppCategory.PRODUCTIVITY,
            productivityDurationMs = 100_000L,
            communicationDurationMs = 0L,
            socialDurationMs = 20_000L,
            entertainmentDurationMs = 0L,
            otherDurationMs = 0L,
            topPackages = emptyList(),
        )

        provider.emit(pushed)

        assertEquals(pushed, provider.summary.first())
    }

    @Test
    fun `topPackages stays whatever was pushed -- the fake does not re-derive it`() = runTest {
        val provider = FakeAppUsageProvider()
        val pushed = FakeAppUsageProvider.DEFAULT_SUMMARY.copy(topPackages = listOf("com.example.app"))

        provider.emit(pushed)

        assertEquals(listOf("com.example.app"), provider.summary.first().topPackages)
    }
}
