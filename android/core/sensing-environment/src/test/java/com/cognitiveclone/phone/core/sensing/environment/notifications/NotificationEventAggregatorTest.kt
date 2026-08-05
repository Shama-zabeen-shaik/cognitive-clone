package com.cognitiveclone.phone.core.sensing.environment.notifications

import android.service.notification.NotificationListenerService
import com.cognitiveclone.phone.core.model.domain.AppCategory
import com.cognitiveclone.phone.core.model.domain.NotificationLoadLevel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class NotificationEventAggregatorTest {

    @Test
    fun `no events yields an empty, LOW-load summary`() {
        val aggregator = NotificationEventAggregator()

        val summary = aggregator.summary.value

        assertEquals(0, summary.postedCount)
        assertEquals(0, summary.removedCount)
        assertEquals(NotificationLoadLevel.LOW, summary.loadLevel)
        assertNull(summary.approximateDismissalRate)
        assertNull(summary.averageTimeToRemovalMs)
    }

    @Test
    fun `posted events raise counts, rate, burst score, and category counts`() {
        val aggregator = NotificationEventAggregator()
        val baseTime = 1_000_000L

        repeat(5) { i ->
            aggregator.onNotificationPosted(
                id = "posted-$i",
                packageName = "com.example.social",
                category = AppCategory.SOCIAL,
                postedAtEpochMs = baseTime + i * 1_000L,
            )
        }

        val summary = aggregator.summary.value
        assertEquals(5, summary.postedCount)
        assertEquals(mapOf("SOCIAL" to 5), summary.categoryCounts)
        assertTrue("expected a positive burst score, was ${summary.burstScore}", summary.burstScore > 0.0)
    }

    @Test
    fun `events older than the 15-minute window are evicted`() {
        val aggregator = NotificationEventAggregator()
        val windowMs = 15 * 60_000L
        val old = 0L
        val now = old + windowMs + 60_000L // 1 minute past the window edge

        aggregator.onNotificationPosted("old", "com.example.a", AppCategory.OTHER, old)
        aggregator.onNotificationPosted("new", "com.example.a", AppCategory.OTHER, now)

        val summary = aggregator.summary.value
        assertEquals(1, summary.postedCount)
    }

    @Test
    fun `burst score saturates at 1_0 and load level reaches OVERLOAD at a high rate`() {
        val aggregator = NotificationEventAggregator()
        val baseTime = 2_000_000L

        // ratePerMinute is postedCount over the fixed 15-minute window, so saturating burst
        // score (normalized at 10/minute) requires at least 150 posted notifications in-window.
        repeat(200) { i ->
            aggregator.onNotificationPosted("p$i", "com.example.a", AppCategory.OTHER, baseTime + i)
        }

        val summary = aggregator.summary.value
        assertEquals(1.0, summary.burstScore, 0.0001)
        assertEquals(NotificationLoadLevel.OVERLOAD, summary.loadLevel)
    }

    @Test
    fun `dismissal rate counts REASON_CANCEL removals against all removals in the window`() {
        val aggregator = NotificationEventAggregator()
        val t = 3_000_000L

        aggregator.onNotificationPosted("a", "com.example.a", AppCategory.OTHER, t)
        aggregator.onNotificationPosted("b", "com.example.a", AppCategory.OTHER, t)
        aggregator.onNotificationPosted("c", "com.example.a", AppCategory.OTHER, t)

        aggregator.onNotificationRemoved("a", "com.example.a", AppCategory.OTHER, t + 1_000, NotificationListenerService.REASON_CANCEL)
        aggregator.onNotificationRemoved("b", "com.example.a", AppCategory.OTHER, t + 2_000, NotificationListenerService.REASON_CANCEL)
        aggregator.onNotificationRemoved("c", "com.example.a", AppCategory.OTHER, t + 3_000, NotificationListenerService.REASON_APP_CANCEL)

        val summary = aggregator.summary.value
        assertEquals(3, summary.removedCount)
        assertEquals(2.0 / 3.0, summary.approximateDismissalRate!!, 0.0001)
    }

    @Test
    fun `average time to removal only counts matched posted-removed pairs`() {
        val aggregator = NotificationEventAggregator()
        val t = 4_000_000L

        aggregator.onNotificationPosted("matched-1", "com.example.a", AppCategory.OTHER, t)
        aggregator.onNotificationPosted("matched-2", "com.example.a", AppCategory.OTHER, t)

        aggregator.onNotificationRemoved("matched-1", "com.example.a", AppCategory.OTHER, t + 1_000, NotificationListenerService.REASON_CANCEL)
        aggregator.onNotificationRemoved("matched-2", "com.example.a", AppCategory.OTHER, t + 3_000, NotificationListenerService.REASON_CANCEL)
        // Removal with no prior posted event recorded (e.g. process just started) -- unmatched, excluded from the average.
        aggregator.onNotificationRemoved("unmatched", "com.example.a", AppCategory.OTHER, t + 5_000, NotificationListenerService.REASON_CANCEL)

        val summary = aggregator.summary.value
        assertEquals(2_000L, summary.averageTimeToRemovalMs)
    }

    @Test
    fun `emptySummary reports LOW load and null rate-derived fields`() {
        val summary = NotificationEventAggregator.emptySummary(nowEpochMs = 5_000L)

        assertEquals(0, summary.postedCount)
        assertEquals(NotificationLoadLevel.LOW, summary.loadLevel)
        assertNull(summary.approximateDismissalRate)
        assertNull(summary.averageTimeToRemovalMs)
    }
}
