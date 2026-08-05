package com.cognitiveclone.phone.core.sensing.environment.notifications

import android.service.notification.NotificationListenerService
import com.cognitiveclone.phone.core.model.domain.AppCategory
import com.cognitiveclone.phone.core.model.domain.NotificationLoadLevel
import com.cognitiveclone.phone.core.model.domain.NotificationLoadSummary
import javax.inject.Inject
import javax.inject.Singleton
import kotlin.math.roundToLong
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Module 5. Plain, DI-friendly aggregator that turns posted/removed
 * notification events -- package name, [AppCategory], timestamp, the
 * system-assigned notification key (used only to correlate a posted event
 * with its later removal, never to look up content), and the removal
 * reason -- into a rolling-window [NotificationLoadSummary].
 *
 * A [NotificationListenerService] is a singleton-per-process Android
 * component the system instantiates, not something Hilt can construct
 * directly: [CognitiveCloneNotificationListenerService] holds an injected
 * reference to this aggregator (via Hilt's `@AndroidEntryPoint` on the
 * Service) and forwards its two callbacks here.
 * [RealNotificationLoadProvider] then just republishes [summary].
 *
 * Every method is expected to be called from a single thread (the
 * Service's callback thread in production, the test thread in tests) --
 * no internal locking is done.
 */
@Singleton
class NotificationEventAggregator @Inject constructor() {

    private val _summary = MutableStateFlow(emptySummary(nowEpochMs = 0L))
    val summary: StateFlow<NotificationLoadSummary> = _summary.asStateFlow()

    private val postedEvents = ArrayDeque<PostedEvent>()
    private val removedEvents = ArrayDeque<RemovedEvent>()

    /** Bounded LRU of postedAt-by-id, used only to compute time-to-removal for matched pairs. */
    private val postedAtById = object : LinkedHashMap<String, Long>(POSTED_ID_CACHE_CAPACITY, 0.75f, true) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, Long>): Boolean =
            size > POSTED_ID_CACHE_CAPACITY
    }

    fun onNotificationPosted(id: String, packageName: String, category: AppCategory, postedAtEpochMs: Long) {
        postedEvents.addLast(PostedEvent(id, packageName, category, postedAtEpochMs))
        postedAtById[id] = postedAtEpochMs
        trimAndPublish(postedAtEpochMs)
    }

    fun onNotificationRemoved(
        id: String,
        packageName: String,
        category: AppCategory,
        removedAtEpochMs: Long,
        reason: Int?,
    ) {
        val postedAt = postedAtById.remove(id)
        val matchedDurationMs = postedAt?.let { removedAtEpochMs - it }
        removedEvents.addLast(RemovedEvent(id, packageName, category, removedAtEpochMs, reason, matchedDurationMs))
        trimAndPublish(removedAtEpochMs)
    }

    private fun trimAndPublish(nowEpochMs: Long) {
        val windowStart = nowEpochMs - WINDOW_DURATION_MS
        while (postedEvents.isNotEmpty() && postedEvents.first().postedAtEpochMs < windowStart) {
            postedEvents.removeFirst()
        }
        while (removedEvents.isNotEmpty() && removedEvents.first().removedAtEpochMs < windowStart) {
            removedEvents.removeFirst()
        }
        _summary.value = buildSummary(windowStart, nowEpochMs)
    }

    private fun buildSummary(windowStart: Long, windowEnd: Long): NotificationLoadSummary {
        val postedCount = postedEvents.size
        val removedCount = removedEvents.size
        val windowMinutes = WINDOW_DURATION_MS / 60_000.0
        val ratePerMinute = postedCount / windowMinutes
        val burstScore = (ratePerMinute / BURST_NORMALIZATION_RATE_PER_MINUTE).coerceIn(0.0, 1.0)
        val loadLevel = loadLevelFor(burstScore)
        val categoryCounts = postedEvents.groupingBy { it.category.name }.eachCount()
        val dismissedCount = removedEvents.count { it.reason == NotificationListenerService.REASON_CANCEL }
        val dismissalRate = if (removedCount == 0) null else dismissedCount.toDouble() / removedCount
        val matchedDurations = removedEvents.mapNotNull { it.matchedDurationMs }
        val averageTimeToRemovalMs = if (matchedDurations.isEmpty()) null else matchedDurations.average().roundToLong()

        return NotificationLoadSummary(
            windowStartEpochMs = windowStart,
            windowEndEpochMs = windowEnd,
            postedCount = postedCount,
            removedCount = removedCount,
            ratePerMinute = ratePerMinute,
            burstScore = burstScore,
            loadLevel = loadLevel,
            categoryCounts = categoryCounts,
            approximateDismissalRate = dismissalRate,
            averageTimeToRemovalMs = averageTimeToRemovalMs,
        )
    }

    private fun loadLevelFor(burstScore: Double): NotificationLoadLevel = when {
        burstScore < LOAD_LEVEL_MODERATE_THRESHOLD -> NotificationLoadLevel.LOW
        burstScore < LOAD_LEVEL_HIGH_THRESHOLD -> NotificationLoadLevel.MODERATE
        burstScore < LOAD_LEVEL_OVERLOAD_THRESHOLD -> NotificationLoadLevel.HIGH
        else -> NotificationLoadLevel.OVERLOAD
    }

    private data class PostedEvent(
        val id: String,
        val packageName: String,
        val category: AppCategory,
        val postedAtEpochMs: Long,
    )

    private data class RemovedEvent(
        val id: String,
        val packageName: String,
        val category: AppCategory,
        val removedAtEpochMs: Long,
        val reason: Int?,
        val matchedDurationMs: Long?,
    )

    companion object {
        /** Notification load is summarized over the trailing 15 minutes. */
        private const val WINDOW_DURATION_MS = 15 * 60_000L

        /**
         * A ratePerMinute at or above this value maps to the maximum burst score
         * of 1.0. Chosen as a round, documentable "busy inbox" threshold: 10
         * notifications per minute. Since ratePerMinute is computed over the
         * fixed 15-minute window (postedCount / 15), saturating burstScore to
         * 1.0 requires at least 150 posted notifications inside the window.
         */
        private const val BURST_NORMALIZATION_RATE_PER_MINUTE = 10.0

        /** burstScore thresholds bucketing into [NotificationLoadLevel]: LOW / MODERATE / HIGH / OVERLOAD. */
        private const val LOAD_LEVEL_MODERATE_THRESHOLD = 0.25
        private const val LOAD_LEVEL_HIGH_THRESHOLD = 0.5
        private const val LOAD_LEVEL_OVERLOAD_THRESHOLD = 0.75

        private const val POSTED_ID_CACHE_CAPACITY = 256

        /** Idle/no-data summary -- used both before any event has arrived and when access isn't granted. */
        fun emptySummary(nowEpochMs: Long): NotificationLoadSummary = NotificationLoadSummary(
            windowStartEpochMs = nowEpochMs - WINDOW_DURATION_MS,
            windowEndEpochMs = nowEpochMs,
            postedCount = 0,
            removedCount = 0,
            ratePerMinute = 0.0,
            burstScore = 0.0,
            loadLevel = NotificationLoadLevel.LOW,
            categoryCounts = emptyMap(),
            approximateDismissalRate = null,
            averageTimeToRemovalMs = null,
        )
    }
}
