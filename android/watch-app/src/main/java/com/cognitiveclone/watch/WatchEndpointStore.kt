package com.cognitiveclone.watch

import android.content.Context

class WatchEndpointStore(context: Context) {
    private val preferences = context.getSharedPreferences("watch_endpoint", Context.MODE_PRIVATE)

    fun primaryEndpoint(): String =
        preferences.getString(KEY_ENDPOINT, null)?.takeIf(::isValid)
            ?: WatchSensingService.DEFAULT_ENDPOINT

    fun save(endpoint: String): Boolean {
        val normalized = endpoint.trim()
        if (!isValid(normalized)) return false
        preferences.edit().putString(KEY_ENDPOINT, normalized).apply()
        return true
    }

    private fun isValid(value: String): Boolean =
        (value.startsWith("ws://") || value.startsWith("wss://")) &&
            value.endsWith("/api/v1/devices/watch/ws")

    companion object {
        private const val KEY_ENDPOINT = "primary_backend_endpoint"
    }
}
