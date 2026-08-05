package com.cognitiveclone.phone.core.sensing.behavior.activity

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import com.cognitiveclone.phone.core.model.domain.ActivityType
import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import com.cognitiveclone.phone.core.permissions.CapabilityManager
import com.cognitiveclone.phone.core.permissions.FakeCapabilitySource
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class RealActivityProviderTest {

    @Test
    fun `emits the unknown default and never throws when activity recognition is permission-denied`() = runTest {
        val fakeSource = FakeCapabilitySource().apply {
            setState(CapabilityNames.ACTIVITY_RECOGNITION, CapabilityState.PERMISSION_DENIED)
        }
        val capabilityManager = CapabilityManager(fakeSource)
        val context = ApplicationProvider.getApplicationContext<Context>()
        val provider = RealActivityProvider(context, capabilityManager)

        val summary = provider.mobilitySummary.first()

        assertEquals(ActivityType.UNKNOWN, summary.current.activityType)
        assertEquals(0, summary.stepCountDelta)
        assertEquals(0L, summary.stationaryDurationMs)
        assertEquals(0L, summary.movementDurationMs)
    }

    @Test
    fun `emits the unknown default when activity recognition is not yet validated`() = runTest {
        // Default capability state for a fresh install -- must not crash
        // or attempt any real Activity Recognition API call either.
        val capabilityManager = CapabilityManager(FakeCapabilitySource())
        val context = ApplicationProvider.getApplicationContext<Context>()
        val provider = RealActivityProvider(context, capabilityManager)

        val summary = provider.mobilitySummary.first()

        assertEquals(ActivityType.UNKNOWN, summary.current.activityType)
    }
}
