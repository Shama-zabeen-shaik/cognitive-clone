package com.cognitiveclone.phone.core.sensing.behavior.usage

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import com.cognitiveclone.phone.core.model.domain.AppCategory
import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import com.cognitiveclone.phone.core.permissions.CapabilityManager
import com.cognitiveclone.phone.core.permissions.FakeCapabilitySource
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class RealAppUsageProviderTest {

    @Test
    fun `emits an idle default and never throws when usage access is permission-denied`() = runTest {
        val fakeSource = FakeCapabilitySource().apply {
            setState(CapabilityNames.USAGE_ACCESS, CapabilityState.PERMISSION_DENIED)
        }
        val capabilityManager = CapabilityManager(fakeSource)
        val context = ApplicationProvider.getApplicationContext<Context>()
        val provider = RealAppUsageProvider(context, capabilityManager, packageLevelDiagnosticsEnabled = false)

        val summary = provider.summary.first()

        assertEquals(0, summary.distinctAppCount)
        assertEquals(AppCategory.OTHER, summary.dominantCategory)
        assertTrue(summary.topPackages.isEmpty())
    }

    @Test
    fun `emits an idle default when usage access is not yet validated`() = runTest {
        val capabilityManager = CapabilityManager(FakeCapabilitySource())
        val context = ApplicationProvider.getApplicationContext<Context>()
        val provider = RealAppUsageProvider(context, capabilityManager, packageLevelDiagnosticsEnabled = true)

        val summary = provider.summary.first()

        assertEquals(0, summary.distinctAppCount)
        assertTrue(summary.topPackages.isEmpty())
    }
}
