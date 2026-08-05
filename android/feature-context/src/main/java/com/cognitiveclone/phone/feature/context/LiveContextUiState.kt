package com.cognitiveclone.phone.feature.context

import com.cognitiveclone.phone.core.model.domain.ActivityType
import com.cognitiveclone.phone.core.model.domain.ConnectionStatus
import com.cognitiveclone.phone.core.model.domain.NetworkType
import com.cognitiveclone.phone.core.model.domain.NotificationLoadLevel
import com.cognitiveclone.phone.core.model.domain.SemanticPlaceType

/**
 * Everything the Live Context screen (Module 14) renders, assembled by
 * [LiveContextViewModel] from six sensing providers, the session's
 * [com.cognitiveclone.phone.core.features.CognitiveFeatureAggregator]
 * (polled, not a flow -- see [LiveContextViewModel]'s doc comment), and
 * [com.cognitiveclone.phone.data.ConnectionRepository].
 */
data class LiveContextUiState(
    val activityType: ActivityType = ActivityType.UNKNOWN,
    val activityConfidencePercent: Int = 0,
    val placeType: SemanticPlaceType = SemanticPlaceType.UNKNOWN,
    val placeLabel: String = "",
    val interactionRatePerMinute: Double = 0.0,
    val notificationLoadLevel: NotificationLoadLevel = NotificationLoadLevel.LOW,
    val notificationBurstScore: Double = 0.0,
    val appSwitchingScore: Double? = null,
    val phoneEngagementScore: Double? = null,
    val batteryPercent: Int = -1,
    val isCharging: Boolean = false,
    val networkType: NetworkType = NetworkType.UNKNOWN,
    val connectionStatus: ConnectionStatus = ConnectionStatus.DISCONNECTED,
    val isLoading: Boolean = true,
    val dataSourceLabel: String = LiveContextFormatting.dataSourceLabel(
        aggregatorActive = false,
        connectionStatus = ConnectionStatus.DISCONNECTED,
    ),
)
