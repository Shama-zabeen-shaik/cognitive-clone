package com.cognitiveclone.phone.feature.onboarding

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(manifest = Config.NONE)
class ConsentStoreTest {

    /**
     * The `preferencesDataStore` property delegate caches its `DataStore`
     * instance for the lifetime of the classloader (by design -- it's meant
     * to be used with one stable application context), so state persists
     * across test methods here regardless of which `Context` instance
     * Robolectric hands back. Clearing the store's own preferences (rather
     * than just deleting the backing file, which the already-cached
     * in-memory instance wouldn't notice) is what actually resets it.
     */
    @Before
    fun clearConsentStore() = runTest {
        val context = ApplicationProvider.getApplicationContext<Context>()
        context.consentDataStore.edit { it.clear() }
    }

    private fun newStore() = ConsentStore(ApplicationProvider.getApplicationContext())

    @Test
    fun `defaults are all enabled except semantic location`() = runTest {
        val store = newStore()
        val consent = store.consent.first()

        ConsentSignals.ALL.forEach { signal ->
            assertEquals(
                "expected default for $signal",
                ConsentSignals.defaultFor(signal),
                consent[signal],
            )
        }
        assertTrue(consent[ConsentSignals.ACTIVITY] == true)
        assertFalse(consent[ConsentSignals.SEMANTIC_LOCATION] == true)
    }

    @Test
    fun `setEnabled persists and is reflected in subsequent reads`() = runTest {
        val store = newStore()

        store.setEnabled(ConsentSignals.SEMANTIC_LOCATION, true)
        store.setEnabled(ConsentSignals.APP_USAGE, false)

        val consent = store.consent.first()
        assertTrue(consent[ConsentSignals.SEMANTIC_LOCATION] == true)
        assertFalse(consent[ConsentSignals.APP_USAGE] == true)
    }

    @Test
    fun `setEnabled round-trips through a fresh store instance backed by the same context`() = runTest {
        val context = ApplicationProvider.getApplicationContext<android.content.Context>()
        ConsentStore(context).setEnabled(ConsentSignals.NOTIFICATIONS, false)

        val reread = ConsentStore(context).consent.first()

        assertFalse(reread[ConsentSignals.NOTIFICATIONS] == true)
    }
}
