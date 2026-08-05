package com.cognitiveclone.phone.core.sensing.behavior.interaction

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import androidx.core.content.ContextCompat
import com.cognitiveclone.phone.core.model.domain.ScreenInteractionSummary
import com.cognitiveclone.phone.core.sensing.behavior.di.DebugRawEventsEnabled
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Real, on-device [ScreenInteractionProvider]. Registers a
 * `BroadcastReceiver` for `ACTION_SCREEN_ON`/`ACTION_SCREEN_OFF`/
 * `ACTION_USER_PRESENT` at runtime -- these three actions are among the
 * handful the system refuses to deliver to a manifest-declared receiver,
 * so `Context.registerReceiver` at collection time is the only option;
 * there is no corresponding `<receiver>` entry in this module's manifest
 * for that reason. No special permission is required.
 *
 * Individual events are aggregated locally by [ScreenInteractionAggregator]
 * and never exposed outside this class as a raw stream unless
 * [debugRawEventsEnabled] is explicitly true (production DI always binds
 * it false -- see `SensingBehaviorModule`), in which case they're also
 * republished on [rawEvents] for a future diagnostics screen.
 */
@Singleton
class RealScreenInteractionProvider @Inject constructor(
    @ApplicationContext private val context: Context,
    @DebugRawEventsEnabled private val debugRawEventsEnabled: Boolean,
) : ScreenInteractionProvider {

    private val aggregator = ScreenInteractionAggregator()
    private val _rawEvents = MutableSharedFlow<ScreenEvent>(extraBufferCapacity = RAW_EVENTS_BUFFER)

    /** Only ever emits when [debugRawEventsEnabled] is true. See class doc. */
    val rawEvents: Flow<ScreenEvent> = _rawEvents.asSharedFlow()

    override val summary: Flow<ScreenInteractionSummary> = callbackFlow {
        fun handle(event: ScreenEvent) {
            aggregator.ingest(event)
            if (debugRawEventsEnabled) _rawEvents.tryEmit(event)
            trySend(aggregator.summarize(event.atEpochMs))
        }

        val receiver = object : BroadcastReceiver() {
            override fun onReceive(receivedContext: Context, intent: Intent) {
                val now = System.currentTimeMillis()
                val event = when (intent.action) {
                    Intent.ACTION_SCREEN_ON -> ScreenEvent.ScreenOn(now)
                    Intent.ACTION_SCREEN_OFF -> ScreenEvent.ScreenOff(now)
                    Intent.ACTION_USER_PRESENT -> ScreenEvent.UserPresent(now)
                    else -> null
                } ?: return
                handle(event)
            }
        }

        val filter = IntentFilter().apply {
            addAction(Intent.ACTION_SCREEN_ON)
            addAction(Intent.ACTION_SCREEN_OFF)
            addAction(Intent.ACTION_USER_PRESENT)
        }
        ContextCompat.registerReceiver(context, receiver, filter, ContextCompat.RECEIVER_NOT_EXPORTED)

        trySend(aggregator.summarize(System.currentTimeMillis()))

        val tickerJob = launch {
            while (isActive) {
                delay(EMIT_INTERVAL_MS)
                trySend(aggregator.summarize(System.currentTimeMillis()))
            }
        }

        awaitClose {
            tickerJob.cancel()
            runCatching { context.unregisterReceiver(receiver) }
        }
    }

    private companion object {
        const val EMIT_INTERVAL_MS = 60_000L
        const val RAW_EVENTS_BUFFER = 32
    }
}
