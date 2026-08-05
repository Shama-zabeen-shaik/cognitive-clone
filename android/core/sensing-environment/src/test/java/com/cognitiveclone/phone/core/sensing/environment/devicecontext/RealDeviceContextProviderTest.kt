package com.cognitiveclone.phone.core.sensing.environment.devicecontext

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

/**
 * Exercises the real Android API surface (BatteryManager, PowerManager,
 * AudioManager, ConnectivityManager, WifiManager, NotificationManager,
 * Settings.System) under Robolectric to confirm it doesn't crash and
 * produces a sane default snapshot -- per spec, exhaustive coverage of
 * every branch isn't required here, only that the real provider is safe
 * to construct and read from.
 */
@RunWith(RobolectricTestRunner::class)
class RealDeviceContextProviderTest {

    @Test
    fun `real provider produces a sane default snapshot without crashing`() = runTest {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val provider = RealDeviceContextProvider(context)

        val snapshot = provider.snapshot.first()

        assertNotNull(snapshot)
        assertTrue(snapshot.batteryPercent in -1..100)
        assertTrue(snapshot.timestampEpochMs > 0)
        assertTrue(snapshot.localTimeBucket in setOf("morning", "afternoon", "evening", "night"))
    }
}
