package com.cognitiveclone.phone.core.sensing.behavior.activity

import com.cognitiveclone.phone.core.model.domain.ActivitySnapshot
import com.cognitiveclone.phone.core.model.domain.ActivityType
import com.cognitiveclone.phone.core.model.domain.MobilitySummary
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class FakeActivityProviderTest {

    @Test
    fun `emits the default summary until a value is pushed`() = runTest {
        val provider = FakeActivityProvider()

        assertEquals(FakeActivityProvider.DEFAULT_SUMMARY, provider.mobilitySummary.first())
    }

    @Test
    fun `emits exactly what is pushed via emit`() = runTest {
        val provider = FakeActivityProvider()
        val pushed = MobilitySummary(
            windowStartEpochMs = 1_000L,
            windowEndEpochMs = 2_000L,
            current = ActivitySnapshot(ActivityType.RUNNING, 95, 1_500L, 500L),
            stepCountDelta = 42,
            stationaryDurationMs = 0L,
            movementDurationMs = 1_000L,
        )

        provider.emit(pushed)

        assertEquals(pushed, provider.mobilitySummary.first())
    }

    @Test
    fun `the most recently pushed value wins`() = runTest {
        val provider = FakeActivityProvider()
        val first = FakeActivityProvider.DEFAULT_SUMMARY.copy(stepCountDelta = 1)
        val second = FakeActivityProvider.DEFAULT_SUMMARY.copy(stepCountDelta = 2)

        provider.emit(first)
        provider.emit(second)

        assertEquals(second, provider.mobilitySummary.first())
    }
}
