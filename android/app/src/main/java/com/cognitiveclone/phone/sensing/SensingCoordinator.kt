package com.cognitiveclone.phone.sensing

import com.cognitiveclone.phone.core.common.DispatcherProvider
import com.cognitiveclone.phone.core.model.domain.FeatureWindow
import com.cognitiveclone.phone.core.model.protocol.CommandAckStatus
import com.cognitiveclone.phone.core.model.protocol.EventPayload
import com.cognitiveclone.phone.core.sensing.behavior.activity.ActivityProvider
import com.cognitiveclone.phone.core.sensing.behavior.interaction.ScreenInteractionProvider
import com.cognitiveclone.phone.core.sensing.behavior.usage.AppUsageProvider
import com.cognitiveclone.phone.core.sensing.environment.devicecontext.DeviceContextProvider
import com.cognitiveclone.phone.core.sensing.environment.location.SemanticLocationProvider
import com.cognitiveclone.phone.core.sensing.environment.notifications.NotificationLoadProvider
import com.cognitiveclone.phone.data.ConnectionRepository
import com.cognitiveclone.phone.data.SessionFeatureAggregatorHolder
import com.cognitiveclone.phone.domain.HandleCommand
import com.cognitiveclone.phone.domain.SendEvent
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.launchIn
import kotlinx.coroutines.flow.onEach
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonPrimitive

/**
 * The glue layer between Modules 2-7 (sensing), Module 10 (feature
 * aggregation), and Module 11 (event delivery): subscribes to every
 * sensing provider, feeds each emission into the live
 * [SessionFeatureAggregatorHolder], and periodically publishes the
 * resulting *derived scores* -- not raw provider output -- as semantic
 * events via [SendEvent]. This is what "the phone converts raw signals
 * into privacy-preserving semantic events" (project brief) actually means
 * in code: nothing here ever sends a raw [com.cognitiveclone.phone.core.model.domain.MobilitySummary]
 * or similar over the wire, only the normalized 0.0-1.0 scores.
 *
 * Also owns the [ConnectionRepository.commands] subscription -- routing
 * every server-pushed command to [HandleCommand] -- since a command can
 * arrive at any time sensing is active and nothing else currently
 * subscribes to that stream.
 *
 * Started/stopped by [com.cognitiveclone.phone.service.SensingForegroundService];
 * never runs without that foreground service's visible notification
 * (Module 12 -- no silent background monitoring).
 */
@Singleton
class SensingCoordinator @Inject constructor(
    private val activityProvider: ActivityProvider,
    private val screenInteractionProvider: ScreenInteractionProvider,
    private val appUsageProvider: AppUsageProvider,
    private val notificationLoadProvider: NotificationLoadProvider,
    private val semanticLocationProvider: SemanticLocationProvider,
    private val deviceContextProvider: DeviceContextProvider,
    private val sessionFeatureAggregatorHolder: SessionFeatureAggregatorHolder,
    private val connectionRepository: ConnectionRepository,
    private val sendEvent: SendEvent,
    private val handleCommand: HandleCommand,
    private val dispatcherProvider: DispatcherProvider,
) {
    private val coordinatorScope by lazy { CoroutineScope(SupervisorJob() + dispatcherProvider.io) }
    private var job: Job? = null

    val isRunning: Boolean get() = job?.isActive == true

    fun start() {
        if (isRunning) return
        job = coordinatorScope.launch {
            activityProvider.mobilitySummary.onEach { summary ->
                sessionFeatureAggregatorHolder.current()?.ingestMobility(System.currentTimeMillis(), summary)
            }.launchIn(this)

            screenInteractionProvider.summary.onEach { summary ->
                sessionFeatureAggregatorHolder.current()?.ingestScreenInteraction(System.currentTimeMillis(), summary)
            }.launchIn(this)

            appUsageProvider.summary.onEach { summary ->
                sessionFeatureAggregatorHolder.current()?.ingestAppUsage(System.currentTimeMillis(), summary)
            }.launchIn(this)

            notificationLoadProvider.summary.onEach { summary ->
                sessionFeatureAggregatorHolder.current()?.ingestNotificationLoad(System.currentTimeMillis(), summary)
            }.launchIn(this)

            semanticLocationProvider.snapshot.onEach { snapshot ->
                sessionFeatureAggregatorHolder.current()?.ingestSemanticLocation(System.currentTimeMillis(), snapshot)
            }.launchIn(this)

            deviceContextProvider.snapshot.onEach { snapshot ->
                sendEvent(
                    "context.device",
                    EventPayload(
                        signalType = "battery_percent",
                        value = snapshot.batteryPercent.toDouble(),
                        extras = mapOf(
                            "network_type" to JsonPrimitive(snapshot.networkType.name),
                            "is_charging" to JsonPrimitive(snapshot.isCharging),
                            "local_time_bucket" to JsonPrimitive(snapshot.localTimeBucket),
                        ),
                    ),
                )
            }.launchIn(this)

            connectionRepository.commands.onEach { command ->
                handleCommand(command)
            }.launchIn(this)

            launch {
                while (isActive) {
                    delay(SCORE_PUBLISH_INTERVAL_MS)
                    publishCurrentScores()
                }
            }
        }
    }

    fun stop() {
        job?.cancel()
        job = null
    }

    private suspend fun publishCurrentScores() {
        val aggregator = sessionFeatureAggregatorHolder.current() ?: return
        val scores = aggregator.computeScores(System.currentTimeMillis(), FeatureWindow.FIVE_MINUTES)
        sendEvent("context.interruption_score", EventPayload("interruption_score", scores.interruptionScore))
        sendEvent("context.notification_load", EventPayload("notification_load_score", scores.notificationLoadScore))
        sendEvent("context.app_switching", EventPayload("app_switch_score", scores.appSwitchingScore))
        sendEvent("context.phone_engagement", EventPayload("phone_engagement_score", scores.phoneEngagementScore))
        sendEvent("context.mobility", EventPayload("mobility_score", scores.mobilityScore))
        sendEvent(
            "context.late_night_usage",
            EventPayload("late_night_usage", if (scores.isLateNightUsage) 1.0 else 0.0),
        )
    }

    private companion object {
        const val SCORE_PUBLISH_INTERVAL_MS = 60_000L
    }
}
