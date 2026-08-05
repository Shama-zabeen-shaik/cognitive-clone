package com.cognitiveclone.phone.core.sensing.behavior.interaction

import com.cognitiveclone.phone.core.model.domain.ScreenInteractionSummary
import kotlinx.coroutines.flow.Flow

/** Module 3 -- publishes a rolling-window [ScreenInteractionSummary] of screen/unlock rhythm. */
interface ScreenInteractionProvider {
    val summary: Flow<ScreenInteractionSummary>
}
