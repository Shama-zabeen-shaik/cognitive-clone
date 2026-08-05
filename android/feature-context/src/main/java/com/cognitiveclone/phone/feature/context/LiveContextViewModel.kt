package com.cognitiveclone.phone.feature.context

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognitiveclone.phone.core.model.domain.DeviceContextSnapshot
import com.cognitiveclone.phone.core.model.domain.FeatureWindow
import com.cognitiveclone.phone.core.model.domain.FeatureWindowScores
import com.cognitiveclone.phone.core.model.domain.MobilitySummary
import com.cognitiveclone.phone.core.model.domain.NotificationLoadSummary
import com.cognitiveclone.phone.core.model.domain.ScreenInteractionSummary
import com.cognitiveclone.phone.core.model.domain.SemanticLocationSnapshot
import com.cognitiveclone.phone.core.sensing.behavior.activity.ActivityProvider
import com.cognitiveclone.phone.core.sensing.behavior.interaction.ScreenInteractionProvider
import com.cognitiveclone.phone.core.sensing.environment.devicecontext.DeviceContextProvider
import com.cognitiveclone.phone.core.sensing.environment.location.SemanticLocationProvider
import com.cognitiveclone.phone.core.sensing.environment.notifications.NotificationLoadProvider
import com.cognitiveclone.phone.data.ConnectionRepository
import com.cognitiveclone.phone.data.SessionFeatureAggregatorHolder
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.stateIn
import javax.inject.Inject

/**
 * Drives the Live Context screen (Module 14) -- a dashboard of everything
 * the phone currently observes about the user, combined from six
 * independent Module 2-7 sensing providers plus the session's rolling
 * cognitive-feature scores.
 *
 * [CognitiveFeatureAggregator][com.cognitiveclone.phone.core.features.CognitiveFeatureAggregator]
 * has no flow of its own -- it's a plain in-memory accumulator fed
 * elsewhere (by whatever app-lifecycle-scoped coordinator ingests the same
 * six providers into it; this screen does not own that ingestion). So
 * [aggregatorScores] is a self-driven periodic poll rather than a
 * subscription, per this module's spec.
 */
@HiltViewModel
class LiveContextViewModel @Inject constructor(
    activityProvider: ActivityProvider,
    screenInteractionProvider: ScreenInteractionProvider,
    notificationLoadProvider: NotificationLoadProvider,
    semanticLocationProvider: SemanticLocationProvider,
    deviceContextProvider: DeviceContextProvider,
    connectionRepository: ConnectionRepository,
    private val sessionFeatureAggregatorHolder: SessionFeatureAggregatorHolder,
) : ViewModel() {

    private data class SensingSnapshot(
        val mobility: MobilitySummary,
        val interaction: ScreenInteractionSummary,
        val notificationLoad: NotificationLoadSummary,
        val location: SemanticLocationSnapshot,
        val deviceContext: DeviceContextSnapshot,
    )

    private val sensingSnapshots: Flow<SensingSnapshot> = combine(
        activityProvider.mobilitySummary,
        screenInteractionProvider.summary,
        notificationLoadProvider.summary,
        semanticLocationProvider.snapshot,
        deviceContextProvider.snapshot,
    ) { mobility, interaction, notificationLoad, location, deviceContext ->
        SensingSnapshot(mobility, interaction, notificationLoad, location, deviceContext)
    }

    /** Polls the session aggregator on a fixed cadence; emits null whenever no session is active. */
    private val aggregatorScores: Flow<FeatureWindowScores?> = flow {
        while (true) {
            val scores = sessionFeatureAggregatorHolder.current()
                ?.computeScores(System.currentTimeMillis(), FeatureWindow.FIVE_MINUTES)
            emit(scores)
            delay(AGGREGATOR_POLL_INTERVAL_MS)
        }
    }

    val state: StateFlow<LiveContextUiState> = combine(
        sensingSnapshots,
        aggregatorScores,
        connectionRepository.state,
    ) { sensing, scores, connection ->
        LiveContextUiState(
            activityType = sensing.mobility.current.activityType,
            activityConfidencePercent = sensing.mobility.current.confidencePercent,
            placeType = sensing.location.place.type,
            placeLabel = sensing.location.place.label,
            interactionRatePerMinute = sensing.interaction.sessionInteractionRatePerMinute,
            notificationLoadLevel = sensing.notificationLoad.loadLevel,
            notificationBurstScore = sensing.notificationLoad.burstScore,
            appSwitchingScore = scores?.appSwitchingScore,
            phoneEngagementScore = scores?.phoneEngagementScore,
            batteryPercent = sensing.deviceContext.batteryPercent,
            isCharging = sensing.deviceContext.isCharging,
            networkType = sensing.deviceContext.networkType,
            connectionStatus = connection.status,
            isLoading = false,
            dataSourceLabel = LiveContextFormatting.dataSourceLabel(
                aggregatorActive = scores != null,
                connectionStatus = connection.status,
            ),
        )
    }.stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(STOP_TIMEOUT_MS),
        initialValue = LiveContextUiState(),
    )

    private companion object {
        const val AGGREGATOR_POLL_INTERVAL_MS = 12_000L
        const val STOP_TIMEOUT_MS = 5_000L
    }
}
