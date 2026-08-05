package com.cognitiveclone.phone.core.sensing.environment.location

import com.cognitiveclone.phone.core.model.domain.SemanticPlace
import com.cognitiveclone.phone.core.model.domain.SemanticPlaceType
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SemanticLocationSnapshotFactoryTest {

    private val match = PlaceMatch(SemanticPlace(SemanticPlaceType.HOME, "Home"), confidencePercent = 90)

    @Test
    fun `rawCoordinates stays null when the diagnostics flag is false`() {
        val snapshot = buildSemanticLocationSnapshot(
            latitude = 37.0,
            longitude = -122.0,
            placeMatch = match,
            timestampEpochMs = 1_000L,
            developmentDiagnosticsEnabled = false,
        )

        assertNull(snapshot.rawCoordinates)
        assertEquals(match.place, snapshot.place)
        assertEquals(90, snapshot.confidencePercent)
    }

    @Test
    fun `rawCoordinates is populated only when the diagnostics flag is true`() {
        val snapshot = buildSemanticLocationSnapshot(
            latitude = 37.0,
            longitude = -122.0,
            placeMatch = match,
            timestampEpochMs = 1_000L,
            developmentDiagnosticsEnabled = true,
        )

        assertEquals(37.0 to -122.0, snapshot.rawCoordinates)
    }
}
