package com.cognitiveclone.phone.core.sensing.environment.notifications

import com.cognitiveclone.phone.core.model.domain.NotificationLoadSummary
import kotlinx.coroutines.flow.Flow

/**
 * Module 5. Rolling-window notification-load signal. See
 * [NotificationLoadSummary] for exactly what is (and is not) captured --
 * metadata only, never notification title/text/sender content.
 */
interface NotificationLoadProvider {
    val summary: Flow<NotificationLoadSummary>
}
