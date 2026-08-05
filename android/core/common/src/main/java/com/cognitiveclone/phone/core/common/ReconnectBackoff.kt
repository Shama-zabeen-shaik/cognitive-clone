package com.cognitiveclone.phone.core.common

import kotlin.math.min
import kotlin.math.pow
import kotlin.random.Random

/**
 * Exponential backoff with full jitter for reconnect/retry scheduling
 * (Module 11). Pure function of `attempt` (0-indexed: 0 is the delay
 * before the *first* retry) so it's trivially unit-testable without real
 * time or a live connection.
 *
 * Formula: `delay = random(0, min(maxDelayMs, baseDelayMs * 2^attempt))`
 * -- "full jitter" (AWS's recommended strategy over fixed/equal jitter):
 * spreads reconnect attempts across the whole backoff range instead of a
 * fixed offset, which matters once real usage means many phones could be
 * reconnecting to the same laptop backend at once.
 */
object ReconnectBackoff {
    const val DEFAULT_BASE_DELAY_MS = 1_000L
    const val DEFAULT_MAX_DELAY_MS = 60_000L

    fun nextDelayMs(
        attempt: Int,
        baseDelayMs: Long = DEFAULT_BASE_DELAY_MS,
        maxDelayMs: Long = DEFAULT_MAX_DELAY_MS,
        random: Random = Random.Default,
    ): Long {
        require(attempt >= 0) { "attempt must be >= 0, was $attempt" }
        val exponential = baseDelayMs.toDouble() * 2.0.pow(attempt)
        val capped = min(exponential, maxDelayMs.toDouble())
        if (capped <= 0.0) return 0L
        return random.nextLong(0L, capped.toLong().coerceAtLeast(1L))
    }
}
