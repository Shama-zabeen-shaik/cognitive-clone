package com.cognitiveclone.phone.core.sensing.environment.location

import com.cognitiveclone.phone.core.model.domain.SemanticLocationSnapshot
import kotlinx.coroutines.flow.Flow

/**
 * Module 6. Optional -- the app remains fully useful without it (see
 * [FakeSemanticLocationProvider]'s [com.cognitiveclone.phone.core.model.domain.SemanticPlaceType.UNKNOWN] default).
 */
interface SemanticLocationProvider {
    val snapshot: Flow<SemanticLocationSnapshot>
}
