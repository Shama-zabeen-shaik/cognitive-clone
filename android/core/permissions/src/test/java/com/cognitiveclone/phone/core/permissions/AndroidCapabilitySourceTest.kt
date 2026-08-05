package com.cognitiveclone.phone.core.permissions

import android.Manifest
import android.app.Application
import android.app.AppOpsManager
import android.os.Process
import androidx.test.core.app.ApplicationProvider
import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

/**
 * Real PackageManager/AppOpsManager/PowerManager-backed checks, run under
 * Robolectric so they're genuinely exercised without a physical device.
 *
 * Pinned to API 33 (`@Config(sdk = ...)`): ACTIVITY_RECOGNITION only became
 * a runtime permission on API 29 (Q), so on Robolectric's un-pinned default
 * SDK (which resolved below 29) that whole check short-circuits to
 * OPERATIONAL unconditionally -- a real device on API 29+ is the target
 * this app actually needs validated (minSdk 26, so both branches matter in
 * production, but only the 29+ one is meaningfully testable here without
 * juggling two separate Robolectric SDK configs for one class).
 *
 * AppOpsManager's shadow defaults every op to MODE_ALLOWED, which doesn't
 * reflect a real device's default-denied usage-access state -- set it
 * explicitly rather than asserting on the shadow's arbitrary default.
 */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [33])
class AndroidCapabilitySourceTest {

    private lateinit var context: Application
    private lateinit var source: AndroidCapabilitySource

    @Before
    fun setUp() {
        context = ApplicationProvider.getApplicationContext()
        source = AndroidCapabilitySource(context)
    }

    @Test
    fun `activity recognition defaults to denied before any grant`() {
        assertEquals(CapabilityState.PERMISSION_DENIED, source.currentState(CapabilityNames.ACTIVITY_RECOGNITION))
    }

    @Test
    fun `notification access defaults to denied before any grant`() {
        assertEquals(CapabilityState.PERMISSION_DENIED, source.currentState(CapabilityNames.NOTIFICATION_ACCESS))
    }

    @Test
    fun `usage access defaults to denied before any grant`() {
        // The AppOpsManager shadow defaults every op to MODE_ALLOWED; set it
        // explicitly to reflect a real device's default-denied state.
        setUsageAccessOpMode(AppOpsManager.MODE_IGNORED)
        assertEquals(CapabilityState.PERMISSION_DENIED, source.currentState(CapabilityNames.USAGE_ACCESS))
    }

    @Test
    fun `usage access becomes operational once the app op is granted`() {
        setUsageAccessOpMode(AppOpsManager.MODE_ALLOWED)
        assertEquals(CapabilityState.OPERATIONAL, source.currentState(CapabilityNames.USAGE_ACCESS))
    }

    private fun setUsageAccessOpMode(mode: Int) {
        val appOps = context.getSystemService(android.content.Context.APP_OPS_SERVICE) as AppOpsManager
        shadowOf(appOps).setMode(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), context.packageName, mode)
    }

    @Test
    fun `location defaults to denied before any grant`() {
        assertEquals(CapabilityState.PERMISSION_DENIED, source.currentState(CapabilityNames.LOCATION))
    }

    @Test
    fun `battery optimization exemption defaults to disabled before any grant`() {
        assertEquals(CapabilityState.DISABLED, source.currentState(CapabilityNames.BATTERY_OPTIMIZATION_EXEMPT))
    }

    @Test
    fun `unknown capability name is unsupported`() {
        assertEquals(CapabilityState.UNSUPPORTED, source.currentState("not_a_real_capability"))
    }

    @Test
    fun `activity recognition becomes operational once the runtime permission is granted`() {
        shadowOf(context).grantPermissions(Manifest.permission.ACTIVITY_RECOGNITION)
        assertEquals(CapabilityState.OPERATIONAL, source.currentState(CapabilityNames.ACTIVITY_RECOGNITION))
    }

    @Test
    fun `location becomes operational once fine location is granted`() {
        shadowOf(context).grantPermissions(Manifest.permission.ACCESS_FINE_LOCATION)
        assertEquals(CapabilityState.OPERATIONAL, source.currentState(CapabilityNames.LOCATION))
    }

    @Test
    fun `location becomes operational with only coarse location granted`() {
        shadowOf(context).grantPermissions(Manifest.permission.ACCESS_COARSE_LOCATION)
        assertEquals(CapabilityState.OPERATIONAL, source.currentState(CapabilityNames.LOCATION))
    }
}
