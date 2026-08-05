package com.cognitiveclone.phone.core.sensing.environment.location

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import com.cognitiveclone.phone.core.model.domain.SemanticPlace
import com.cognitiveclone.phone.core.model.domain.SemanticPlaceType
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class SemanticPlaceConfigStoreTest {

    // Robolectric's app-files sandbox for this test class can persist across test methods, and
    // DataStore backs its Preferences with a real file under it -- explicitly clear before every
    // test so one test's writes can't leak into the next test's assertions.
    @Before
    fun clearConfiguredPlaces() = runBlocking {
        store().setConfiguredPlaces(emptyList())
    }

    private fun store(): SemanticPlaceConfigStore =
        SemanticPlaceConfigStore(ApplicationProvider.getApplicationContext<Context>())

    @Test
    fun `configured places round-trip through the store, including separator characters in labels`() = runTest {
        val store = store()

        val places = listOf(
            ConfiguredPlace(SemanticPlace(SemanticPlaceType.HOME, "Home | Mom's place"), 37.1, -122.1, 100f),
            ConfiguredPlace(SemanticPlace(SemanticPlaceType.OFFICE, "Work\ndesk"), 37.2, -122.2, 200f),
        )

        store.setConfiguredPlaces(places)

        assertEquals(places, store.configuredPlaces.first())
    }

    @Test
    fun `no configured places decodes to an empty list`() = runTest {
        assertEquals(emptyList<ConfiguredPlace>(), store().configuredPlaces.first())
    }
}
