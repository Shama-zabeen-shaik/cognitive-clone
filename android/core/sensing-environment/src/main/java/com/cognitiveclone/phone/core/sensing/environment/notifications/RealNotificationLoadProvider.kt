package com.cognitiveclone.phone.core.sensing.environment.notifications

import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import com.cognitiveclone.phone.core.model.domain.NotificationLoadSummary
import com.cognitiveclone.phone.core.permissions.CapabilityManager
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine

/**
 * Real Module 5 provider. Actual event collection happens in
 * [CognitiveCloneNotificationListenerService] via [NotificationEventAggregator]
 * regardless of this class -- Android grants/revokes listener access
 * independently of anything in-process. This class's job is to gate what
 * is *exposed* to the rest of the app on
 * [CapabilityNames.NOTIFICATION_ACCESS] being [CapabilityState.OPERATIONAL],
 * so a caller never sees stale or misleading data from before access was
 * granted or after it was revoked.
 */
@Singleton
class RealNotificationLoadProvider @Inject constructor(
    private val aggregator: NotificationEventAggregator,
    private val capabilityManager: CapabilityManager,
) : NotificationLoadProvider {

    override val summary: Flow<NotificationLoadSummary> =
        combine(aggregator.summary, capabilityManager.capabilities) { summary, capabilities ->
            val operational = capabilities[CapabilityNames.NOTIFICATION_ACCESS] == CapabilityState.OPERATIONAL
            if (operational) summary else NotificationEventAggregator.emptySummary(System.currentTimeMillis())
        }
}
