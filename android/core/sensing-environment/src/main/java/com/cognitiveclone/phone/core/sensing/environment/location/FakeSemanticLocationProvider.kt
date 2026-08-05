package com.cognitiveclone.phone.core.sensing.environment.location

import com.cognitiveclone.phone.core.model.domain.SemanticLocationSnapshot
import com.cognitiveclone.phone.core.model.domain.SemanticPlace
import com.cognitiveclone.phone.core.model.domain.SemanticPlaceType
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Scriptable, deterministic double. Defaults to [SemanticPlaceType.UNKNOWN]
 * so the app remains fully useful without real location, matching
 * [RealSemanticLocationProvider]'s behavior when location access isn't granted.
 */
class FakeSemanticLocationProvider(
    initial: SemanticLocationSnapshot = SemanticLocationSnapshot(
        place = SemanticPlace(SemanticPlaceType.UNKNOWN, "Unknown"),
        confidencePercent = 0,
        timestampEpochMs = 0L,
        rawCoordinates = null,
    ),
) : SemanticLocationProvider {

    private val _snapshot = MutableStateFlow(initial)
    override val snapshot: Flow<SemanticLocationSnapshot> = _snapshot.asStateFlow()

    fun emit(snapshot: SemanticLocationSnapshot) {
        _snapshot.value = snapshot
    }
}
