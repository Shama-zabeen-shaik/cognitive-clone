package com.cognitiveclone.phone.core.common

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class RedactedLoggerTest {

    @Test
    fun `redact never returns the full original value`() {
        val token = "super-secret-session-token-value"
        val redacted = RedactedLogger.redact(token)
        assertFalse(redacted.contains(token))
        assertFalse("redacted output should not leak the tail of the token", redacted.contains("token-value"))
    }

    @Test
    fun `redact reports empty for null or blank input`() {
        assertEquals("<empty>", RedactedLogger.redact(null))
        assertEquals("<empty>", RedactedLogger.redact(""))
    }

    @Test
    fun `redact includes only a short prefix and the length`() {
        val redacted = RedactedLogger.redact("abcdefghij")
        assertEquals("abcd***(len=10)", redacted)
    }
}
