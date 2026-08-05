package com.cognitiveclone.phone.core.sensing.behavior.usage

import com.cognitiveclone.phone.core.model.domain.AppUsageSummary
import kotlinx.coroutines.flow.Flow

/** Module 4 -- publishes a rolling-window [AppUsageSummary] of foreground app usage. */
interface AppUsageProvider {
    val summary: Flow<AppUsageSummary>
}
