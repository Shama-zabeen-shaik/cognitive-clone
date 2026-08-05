package com.cognitiveclone.phone.core.model.domain

/**
 * Everything the client learns from a successful `registration_ack` frame,
 * held for the lifetime of the WebSocket session. `sessionToken` must never
 * be logged or persisted in plaintext (see core/common redacted logger and
 * core/network's encrypted token store).
 */
data class SessionInfo(
    val sessionId: String,
    val sessionToken: String,
    val serverTime: String,
    val deviceId: String,
)

/** Coarse connectivity state surfaced to the UI / diagnostics screen. */
enum class ConnectionStatus {
    DISCONNECTED,
    CONNECTING,
    REGISTERING,
    CONNECTED,
    RECONNECTING,
    REJECTED,
}

/**
 * Full observable connection state (Module 1) — device identity, session
 * lifecycle timestamps, and queue depth, all exposed as a single
 * `StateFlow<ConnectionState>` from `data.ConnectionRepository`.
 */
data class ConnectionState(
    val status: ConnectionStatus = ConnectionStatus.DISCONNECTED,
    val deviceId: String? = null,
    val session: SessionInfo? = null,
    val connectionMode: ConnectionMode = ConnectionMode.USB_ADB,
    val sessionStartedAtEpochMs: Long? = null,
    val sessionStoppedAtEpochMs: Long? = null,
    val sessionDurationMs: Long? = null,
    val lastConnectionAtEpochMs: Long? = null,
    val lastHeartbeatAtEpochMs: Long? = null,
    val lastSyncAtEpochMs: Long? = null,
    val queueSize: Int = 0,
    val lastError: String? = null,
)
