package com.cognitiveclone.phone.core.sensing.environment.location

import com.cognitiveclone.phone.core.model.domain.SemanticPlace
import com.cognitiveclone.phone.core.model.domain.SemanticPlaceType
import org.junit.Assert.assertEquals
import org.junit.Test

class SemanticPlaceClassifierTest {

    private val home = ConfiguredPlace(
        place = SemanticPlace(SemanticPlaceType.HOME, "Home"),
        latitude = 37.4220,
        longitude = -122.0841,
        radiusMeters = 100f,
    )

    private val office = ConfiguredPlace(
        place = SemanticPlace(SemanticPlaceType.OFFICE, "Office"),
        latitude = 37.7749,
        longitude = -122.4194,
        radiusMeters = 150f,
    )

    @Test
    fun `point at a configured place's center classifies as that place with max confidence`() {
        val match = SemanticPlaceClassifier.classify(home.latitude, home.longitude, listOf(home, office))

        assertEquals(SemanticPlaceType.HOME, match.place.type)
        assertEquals(100, match.confidencePercent)
    }

    @Test
    fun `point outside every configured radius classifies as UNKNOWN with zero confidence`() {
        // Roughly halfway between the two configured places -- well outside both radii.
        val match = SemanticPlaceClassifier.classify(37.6, -122.25, listOf(home, office))

        assertEquals(SemanticPlaceType.UNKNOWN, match.place.type)
        assertEquals(0, match.confidencePercent)
    }

    @Test
    fun `nearest configured place within its radius wins even when a farther one also contains the point`() {
        // ~55m north of home's center -- inside its own 5000m radius, but strictly farther from
        // the query point (home's exact center, distance 0) than home itself.
        val overlappingLargeRadius = ConfiguredPlace(
            place = SemanticPlace(SemanticPlaceType.GYM, "Gym"),
            latitude = home.latitude + 0.0005,
            longitude = home.longitude,
            radiusMeters = 5_000f,
        )

        val match = SemanticPlaceClassifier.classify(home.latitude, home.longitude, listOf(overlappingLargeRadius, home))

        assertEquals(SemanticPlaceType.HOME, match.place.type)
    }

    @Test
    fun `empty configured place list always classifies as UNKNOWN`() {
        val match = SemanticPlaceClassifier.classify(0.0, 0.0, emptyList())

        assertEquals(SemanticPlaceType.UNKNOWN, match.place.type)
    }
}
