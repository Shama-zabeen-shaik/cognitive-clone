package com.cognitiveclone.phone.feature.settings

/**
 * Parses [input] as a valid TCP port. Returns the parsed port if it is an
 * integer in `1..65535`, or `null` otherwise (not a number, out of range,
 * blank, etc.) -- callers should surface `null` as a validation error rather
 * than calling `ConnectionProfileStore.updatePort` with it.
 */
fun parseValidPort(input: String): Int? {
    val port = input.trim().toIntOrNull() ?: return null
    return port.takeIf { it in 1..65535 }
}
