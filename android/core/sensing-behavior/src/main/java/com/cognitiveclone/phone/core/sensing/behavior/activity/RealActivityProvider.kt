package com.cognitiveclone.phone.core.sensing.behavior.activity

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import androidx.core.content.ContextCompat
import com.cognitiveclone.phone.core.model.domain.ActivitySnapshot
import com.cognitiveclone.phone.core.model.domain.ActivityType
import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import com.cognitiveclone.phone.core.model.domain.MobilitySummary
import com.cognitiveclone.phone.core.permissions.CapabilityManager
import com.google.android.gms.location.ActivityRecognition
import com.google.android.gms.location.ActivityTransition
import com.google.android.gms.location.ActivityTransitionRequest
import com.google.android.gms.location.ActivityTransitionResult
import com.google.android.gms.location.DetectedActivity
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Real, on-device [ActivityProvider] backed by the Activity Recognition
 * Transition API (`ActivityRecognitionClient` from `play-services-location`).
 *
 * Gated behind `CapabilityNames.ACTIVITY_RECOGNITION == OPERATIONAL`: when
 * not operational, this never touches the Activity Recognition client at
 * all -- it just republishes an idle [ActivityType.UNKNOWN] summary on the
 * same cadence, and re-checks the capability on every tick in case it
 * later becomes available. Any runtime failure while registering (e.g.
 * Play Services unavailable on this device) is swallowed the same way --
 * this provider never throws, it only ever falls back to reporting less
 * data than it hoped to.
 *
 * A new [ActivityRecognitionClient][com.google.android.gms.location.ActivityRecognitionClient]
 * registration (and `BroadcastReceiver`) is created per collector of
 * [mobilitySummary] and torn down when that collection stops -- this is a
 * cold flow, not a shared hot stream.
 */
@Singleton
class RealActivityProvider @Inject constructor(
    @ApplicationContext private val context: Context,
    private val capabilityManager: CapabilityManager,
) : ActivityProvider {

    private val tracker = MobilityWindowTracker()

    override val mobilitySummary: Flow<MobilitySummary> = callbackFlow {
        var receiver: BroadcastReceiver? = null
        var registrationAttempted = false

        fun isOperational(): Boolean =
            capabilityManager.stateOf(CapabilityNames.ACTIVITY_RECOGNITION) == CapabilityState.OPERATIONAL

        fun currentSummary(): MobilitySummary {
            val now = System.currentTimeMillis()
            return if (isOperational()) tracker.summarize(now) else defaultSummary(now)
        }

        // Only ever touches the real Activity Recognition API once the
        // capability has actually been reported OPERATIONAL -- a denied or
        // not-yet-validated capability means this block never runs, so
        // there is nothing here that can throw before that gate passes.
        fun tryRegisterIfOperational() {
            if (registrationAttempted || !isOperational()) return
            registrationAttempted = true
            try {
                val onTransition = object : BroadcastReceiver() {
                    override fun onReceive(receivedContext: Context, intent: Intent) {
                        if (!ActivityTransitionResult.hasResult(intent)) return
                        val result = ActivityTransitionResult.extractResult(intent) ?: return
                        // Using receipt time rather than converting
                        // event.elapsedRealTimeNanos -- close enough for a
                        // rolling window measured in minutes, and avoids an
                        // untestable elapsedRealtime()/currentTimeMillis()
                        // offset calculation.
                        val now = System.currentTimeMillis()
                        result.transitionEvents
                            .filter { it.transitionType == ActivityTransition.ACTIVITY_TRANSITION_ENTER }
                            .forEach { event -> tracker.recordTransition(mapDetectedActivity(event.activityType), now) }
                        trySend(currentSummary())
                    }
                }
                receiver = onTransition
                ContextCompat.registerReceiver(
                    context,
                    onTransition,
                    IntentFilter(ACTIVITY_TRANSITION_ACTION),
                    ContextCompat.RECEIVER_NOT_EXPORTED,
                )

                val pendingIntent = PendingIntent.getBroadcast(
                    context,
                    PENDING_INTENT_REQUEST_CODE,
                    Intent(ACTIVITY_TRANSITION_ACTION),
                    PendingIntent.FLAG_MUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
                )
                val request = ActivityTransitionRequest(trackedTransitions())
                ActivityRecognition.getClient(context)
                    .requestActivityTransitionUpdates(request, pendingIntent)
                    .addOnFailureListener {
                        // Capability check passed, but the live call still
                        // failed (e.g. Play Services unavailable/outdated).
                        // Fall back to periodic default/tracker-based
                        // emission only -- never crash the provider.
                    }
            } catch (e: Exception) {
                // Never let a real-API failure escape this provider.
            }
        }

        tryRegisterIfOperational()
        trySend(currentSummary())

        val tickerJob = launch {
            while (isActive) {
                delay(EMIT_INTERVAL_MS)
                tryRegisterIfOperational()
                trySend(currentSummary())
            }
        }

        awaitClose {
            tickerJob.cancel()
            receiver?.let { runCatching { context.unregisterReceiver(it) } }
        }
    }

    private fun defaultSummary(nowEpochMs: Long): MobilitySummary = MobilitySummary(
        windowStartEpochMs = nowEpochMs - MobilityWindowTracker.DEFAULT_WINDOW_MS,
        windowEndEpochMs = nowEpochMs,
        current = ActivitySnapshot(
            activityType = ActivityType.UNKNOWN,
            confidencePercent = 0,
            startedAtEpochMs = nowEpochMs,
            currentDurationMs = 0L,
        ),
        stepCountDelta = 0,
        stationaryDurationMs = 0L,
        movementDurationMs = 0L,
    )

    private fun trackedTransitions(): List<ActivityTransition> =
        TRACKED_DETECTED_ACTIVITIES.map { type ->
            ActivityTransition.Builder()
                .setActivityType(type)
                .setActivityTransition(ActivityTransition.ACTIVITY_TRANSITION_ENTER)
                .build()
        }

    private fun mapDetectedActivity(detectedActivityType: Int): ActivityType = when (detectedActivityType) {
        DetectedActivity.STILL -> ActivityType.STILL
        DetectedActivity.WALKING -> ActivityType.WALKING
        DetectedActivity.RUNNING -> ActivityType.RUNNING
        DetectedActivity.ON_BICYCLE -> ActivityType.CYCLING
        DetectedActivity.IN_VEHICLE -> ActivityType.IN_VEHICLE
        else -> ActivityType.UNKNOWN
    }

    private companion object {
        const val EMIT_INTERVAL_MS = 60_000L
        const val ACTIVITY_TRANSITION_ACTION =
            "com.cognitiveclone.phone.core.sensing.behavior.ACTIVITY_TRANSITION"
        const val PENDING_INTENT_REQUEST_CODE = 4201
        val TRACKED_DETECTED_ACTIVITIES = listOf(
            DetectedActivity.STILL,
            DetectedActivity.WALKING,
            DetectedActivity.RUNNING,
            DetectedActivity.ON_BICYCLE,
            DetectedActivity.IN_VEHICLE,
        )
    }
}
