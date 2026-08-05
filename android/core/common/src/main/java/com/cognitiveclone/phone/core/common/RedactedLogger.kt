package com.cognitiveclone.phone.core.common

import android.util.Log

/**
 * The only logging entry point this app should use. It exists to make the
 * privacy rule structural rather than a code-review convention: notification
 * content, message content, raw payload values that could be message text,
 * and tokens (pairing token / session token) must never reach Logcat.
 *
 * Callers pass counts, event *types*, connection states, capability names,
 * etc. — never free-text payload values. [redact] is provided for the rare
 * case a caller has a string that might legitimately be sensitive (e.g. an
 * exception message that could echo back user input) and wants it masked
 * rather than omitted entirely.
 */
object RedactedLogger {
    private const val GLOBAL_TAG = "CognitiveClone"

    fun d(tag: String, message: String) {
        Log.d(scoped(tag), message)
    }

    fun i(tag: String, message: String) {
        Log.i(scoped(tag), message)
    }

    fun w(tag: String, message: String, throwable: Throwable? = null) {
        if (throwable != null) Log.w(scoped(tag), message, throwable) else Log.w(scoped(tag), message)
    }

    fun e(tag: String, message: String, throwable: Throwable? = null) {
        if (throwable != null) Log.e(scoped(tag), message, throwable) else Log.e(scoped(tag), message)
    }

    /**
     * Masks a value that might be sensitive, keeping only enough to confirm
     * presence/shape in logs (e.g. "a1b2***(len=24)") without leaking content.
     * Use for anything that could be a token, notification text, or message body.
     */
    fun redact(value: String?): String {
        if (value.isNullOrEmpty()) return "<empty>"
        val prefix = value.take(4)
        return "$prefix***(len=${value.length})"
    }

    private fun scoped(tag: String): String = "$GLOBAL_TAG.$tag"
}
