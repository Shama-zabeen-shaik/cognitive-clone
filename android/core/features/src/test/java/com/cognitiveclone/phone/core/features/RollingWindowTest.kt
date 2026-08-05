package com.cognitiveclone.phone.core.features

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class RollingWindowTest {

    @Test
    fun `mean and sum reflect only samples currently in range`() {
        val window = RollingWindow(durationMs = 60_000L)
        window.add(nowEpochMs = 0L, value = 10.0)
        window.add(nowEpochMs = 30_000L, value = 20.0)

        assertEquals(15.0, window.mean(nowEpochMs = 30_000L)!!, 0.0001)
        assertEquals(30.0, window.sum(nowEpochMs = 30_000L), 0.0001)
        assertEquals(2, window.count(nowEpochMs = 30_000L))
    }

    @Test
    fun `samples older than the window duration are pruned`() {
        val window = RollingWindow(durationMs = 60_000L)
        window.add(nowEpochMs = 0L, value = 10.0)
        window.add(nowEpochMs = 10_000L, value = 20.0)

        // 90s later, the window only covers the last 60s -- both samples are now stale.
        assertNull(window.mean(nowEpochMs = 90_000L))
        assertEquals(0, window.count(nowEpochMs = 90_000L))
    }

    @Test
    fun `partial pruning keeps only samples within the trailing window`() {
        val window = RollingWindow(durationMs = 60_000L)
        window.add(nowEpochMs = 0L, value = 100.0)
        window.add(nowEpochMs = 50_000L, value = 5.0)

        // At t=70s, the window covers [10s, 70s]; the t=0 sample just fell out.
        assertEquals(5.0, window.mean(nowEpochMs = 70_000L)!!, 0.0001)
        assertEquals(1, window.count(nowEpochMs = 70_000L))
    }

    @Test
    fun `empty window returns null mean and zero sum`() {
        val window = RollingWindow(durationMs = 60_000L)
        assertNull(window.mean(nowEpochMs = 0L))
        assertEquals(0.0, window.sum(nowEpochMs = 0L), 0.0001)
    }

    @Test
    fun `sumPerMinute normalizes by the fixed window duration`() {
        val window = RollingWindow(durationMs = 5 * 60_000L) // 5-minute window
        repeat(10) { window.add(nowEpochMs = it * 1000L, value = 1.0) }

        // 10 events accumulated inside a 5-minute window -> 2 events/minute.
        assertEquals(2.0, window.sumPerMinute(nowEpochMs = 10_000L), 0.0001)
    }

    @Test
    fun `unbounded session window never evicts and normalizes by elapsed time`() {
        val session = RollingWindow(durationMs = null)
        session.add(nowEpochMs = 0L, value = 1.0)
        session.add(nowEpochMs = 10 * 60_000L, value = 1.0) // 10 minutes later

        // Still both retained despite the 10-minute gap (unbounded).
        assertEquals(2, session.count(nowEpochMs = 20 * 60_000L))
        // Elapsed since the oldest sample at t=20min is 20 minutes -> 2 events / 20 min = 0.1/min.
        assertEquals(0.1, session.sumPerMinute(nowEpochMs = 20 * 60_000L), 0.0001)
    }

    @Test
    fun `sumPerMinute on an empty unbounded window is zero, not a division error`() {
        val session = RollingWindow(durationMs = null)
        assertTrue(session.sumPerMinute(nowEpochMs = 12345L) == 0.0)
    }
}
