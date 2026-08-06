package com.cognitiveclone.watch

import android.content.Context

class WatchEndpointStore(context: Context) {
    private val preferences = context.getSharedPreferences("watch_endpoint", Context.MODE_PRIVATE)

    fun primaryEndpoint(): String =
        preferences.getString(KEY_ENDPOINT, null)?.takeIf(::isValidWebSocketUrl)
            ?: WatchSensingService.DEFAULT_ENDPOINT

    fun save(endpoint: String): Boolean {
        if (!isValidWebSocketUrl(endpoint)) return false
        preferences.edit().putString(KEY_ENDPOINT, endpoint).apply()
        return true
    }

    private fun isValidWebSocketUrl(value: String): Boolean =
        (value.startsWith("ws://") || value.startsWith("wss://")) &&
            value.endsWith("/api/v1/devices/watch/ws")

    companion object {
        const val EXTRA_ENDPOINT = "watch_endpoint"
        private const val KEY_ENDPOINT = "primary_backend_endpoint"
    }
}
