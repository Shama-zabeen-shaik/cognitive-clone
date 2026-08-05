package com.cognitiveclone.phone.core.sensing.behavior.interaction

import android.content.Context
import android.os.Build
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/**
 * Pinned to API 33 (Tiramisu) -- see [RealScreenInteractionProvider], which
 * calls `ContextCompat.registerReceiver(..., RECEIVER_NOT_EXPORTED)`. Below
 * API 33, androidx.core emulates the not-exported flag with a
 * self-signature-protected permission dance (see this module's manifest for
 * the full explanation); Robolectric's `ShadowPackageManager` does not
 * reliably emulate that signature-permission check for a package's own
 * manifest-declared `<permission>`, so this test fails there with "Permission
 * ...DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION is required" even though the
 * real manifest declaration (confirmed present in the merged manifest) is
 * correct and works on a real device on any API level. At API 33+ the OS
 * supports the not-exported flag natively, so androidx.core's problematic
 * permission-based emulation path -- and this Robolectric gap -- are both
 * bypassed entirely. Root-caused via the merged manifest inspection in
 * `core/sensing-behavior/build/intermediates/packaged_manifests` before
 * reaching for this pin; this is not a blind "make the flaky test pass."
 */
@Config(sdk = [Build.VERSION_CODES.TIRAMISU])
@RunWith(RobolectricTestRunner::class)
class RealScreenInteractionProviderTest {

    @Test
    fun `registers its runtime receiver and emits an initial idle summary without throwing`() = runTest {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val provider = RealScreenInteractionProvider(context, debugRawEventsEnabled = false)

        val summary = provider.summary.first()

        assertEquals(0, summary.unlockCount)
        assertEquals(0L, summary.screenOnDurationMs)
    }
}
