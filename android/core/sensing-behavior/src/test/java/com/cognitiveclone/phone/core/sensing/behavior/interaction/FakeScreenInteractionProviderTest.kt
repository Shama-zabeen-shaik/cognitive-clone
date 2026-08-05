package com.cognitiveclone.phone.core.sensing.behavior.interaction

import com.cognitiveclone.phone.core.model.domain.ScreenInteractionSummary
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class FakeScreenInteractionProviderTest {

    @Test
    fun `emits the default summary until a value is pushed`() = runTest {
        val provider = FakeScreenInteractionProvider()

        assertEquals(FakeScreenInteractionProvider.DEFAULT_SUMMARY, provider.summary.first())
    }

    @Test
    fun `emits exactly what is pushed via emit`() = runTest {
        val provider = FakeScreenInteractionProvider()
        val pushed = ScreenInteractionSummary(
            windowStartEpochMs = 1_000L,
            windowEndEpochMs = 61_000L,
            screenOnDurationMs = 30_000L,
            unlockCount = 5,
            averageTimeBetweenUnlocksMs = 12_000L,
            rapidUnlockCount = 2,
            interactionBurstCount = 1,
            sessionInteractionRatePerMinute = 3.0,
            isLateNightUsage = true,
        )

        provider.emit(pushed)

        assertEquals(pushed, provider.summary.first())
    }
}
