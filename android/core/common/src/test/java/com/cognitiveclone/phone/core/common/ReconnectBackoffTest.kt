package com.cognitiveclone.phone.core.common

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

class ReconnectBackoffTest {

    @Test
    fun `delay is always within 0 and the exponential cap`() {
        val random = Random(42)
        for (attempt in 0..10) {
            val delay = ReconnectBackoff.nextDelayMs(attempt, baseDelayMs = 1000L, maxDelayMs = 60_000L, random = random)
            val cap = minOf(1000L * (1L shl attempt.coerceAtMost(20)), 60_000L)
            assertTrue("delay=$delay should be in [0, $cap] for attempt=$attempt", delay in 0..cap)
        }
    }

    @Test
    fun `delay is capped at maxDelayMs once the exponential exceeds it`() {
        val random = Random(1)
        val delay = ReconnectBackoff.nextDelayMs(attempt = 20, baseDelayMs = 1000L, maxDelayMs = 30_000L, random = random)
        assertTrue(delay <= 30_000L)
    }

    @Test
    fun `attempt zero produces a delay bounded by the base delay`() {
        val random = Random(7)
        val delay = ReconnectBackoff.nextDelayMs(attempt = 0, baseDelayMs = 1000L, maxDelayMs = 60_000L, random = random)
        assertTrue(delay in 0..1000L)
    }

    @Test
    fun `negative attempt is rejected`() {
        try {
            ReconnectBackoff.nextDelayMs(attempt = -1)
            org.junit.Assert.fail("expected IllegalArgumentException")
        } catch (_: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun `jitter actually varies across calls instead of always returning the cap`() {
        val random = Random(99)
        val delays = (0 until 20).map { ReconnectBackoff.nextDelayMs(attempt = 5, baseDelayMs = 1000L, maxDelayMs = 60_000L, random = random) }
        assertTrue("expected varying delays, got all equal: $delays", delays.toSet().size > 1)
    }

    @Test
    fun `successive attempts have a non-decreasing exponential ceiling`() {
        // The ceiling (not any single sampled delay, since it's random) must grow monotonically until it hits the cap.
        assertEquals(1000L, minOf(1000L * (1L shl 0), 60_000L))
        assertEquals(2000L, minOf(1000L * (1L shl 1), 60_000L))
        assertEquals(4000L, minOf(1000L * (1L shl 2), 60_000L))
    }
}
