package com.cognitiveclone.phone.feature.settings

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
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
class SignalSettingsStoreTest {

    private lateinit var store: SignalSettingsStore

    @Before
    fun setUp() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        // `context.signalSettingsDataStore` is a process-wide singleton (keyed
        // by file path, not by Context instance) that persists in memory for
        // the lifetime of this test JVM -- deleting the backing file on disk
        // would not be seen by the already-created instance. Clear its
        // in-memory Preferences directly so every test starts genuinely
        // empty regardless of what earlier test methods in this class did.
        runBlocking { context.signalSettingsDataStore.edit { it.clear() } }
        store = SignalSettingsStore(context)
    }

    @Test
    fun `signalStates defaults every known signal to enabled`() = runTest {
        val states = store.signalStates.first()
        assertEquals(SignalNames.ALL.toSet(), states.keys)
        assertTrue(states.values.all { it })
    }

    @Test
    fun `setSignalEnabled persists false and round-trips it back`() = runTest {
        store.setSignalEnabled(SignalNames.NOTIFICATION_LOAD, false)

        val states = store.signalStates.first()
        assertFalse(states.getValue(SignalNames.NOTIFICATION_LOAD))
        // Untouched signals are unaffected by another signal's toggle.
        assertTrue(states.getValue(SignalNames.ACTIVITY))
    }

    @Test
    fun `setSignalEnabled can be toggled back to true`() = runTest {
        store.setSignalEnabled(SignalNames.SEMANTIC_LOCATION, false)
        store.setSignalEnabled(SignalNames.SEMANTIC_LOCATION, true)

        assertTrue(store.signalStates.first().getValue(SignalNames.SEMANTIC_LOCATION))
    }

    @Test
    fun `sensingEnabled defaults to true and round-trips through DataStore`() = runTest {
        assertTrue(store.sensingEnabled.first())

        store.setSensingEnabled(false)
        assertFalse(store.sensingEnabled.first())

        store.setSensingEnabled(true)
        assertTrue(store.sensingEnabled.first())
    }
}
