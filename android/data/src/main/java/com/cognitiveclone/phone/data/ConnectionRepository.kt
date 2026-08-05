package com.cognitiveclone.phone.data

import android.os.Build
import com.cognitiveclone.phone.core.common.AppError
import com.cognitiveclone.phone.core.common.AppResult
import com.cognitiveclone.phone.core.common.DispatcherProvider
import com.cognitiveclone.phone.core.database.QueuedEventDao
import com.cognitiveclone.phone.core.model.domain.ConnectionMode
import com.cognitiveclone.phone.core.model.domain.ConnectionState
import com.cognitiveclone.phone.core.model.domain.ConnectionStatus
import com.cognitiveclone.phone.core.model.domain.DeviceIdentity
import com.cognitiveclone.phone.core.model.domain.SessionInfo
import com.cognitiveclone.phone.core.model.protocol.InboundFrame
import com.cognitiveclone.phone.core.model.protocol.ProtocolCapability
import com.cognitiveclone.phone.core.model.protocol.RegisterFrame
import com.cognitiveclone.phone.core.network.ConnectionProfileStore
import com.cognitiveclone.phone.core.network.DeviceWebSocketClient
import com.cognitiveclone.phone.core.network.PairingTokenClient
import com.cognitiveclone.phone.core.network.SecureTokenStore
import com.cognitiveclone.phone.core.network.SocketEvent
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Module 1 — the single source of truth for the phone's connection to the
 * laptop backend: device identity, session lifecycle timestamps, and queue
 * depth, all as one observable [StateFlow]<[ConnectionState]>.
 *
 * The state machine is deliberately split from socket I/O: every `on*`
 * function below is a pure state transition driven by an event, so it can
 * be unit tested by calling it directly (see `ConnectionRepositoryTest`)
 * without a live WebSocket. [connect] wires those transitions to a real
 * [DeviceWebSocketClient] session; full reconnect/backoff policy is a later
 * pass (this one proves the state machine + the plumbing compiles/works).
 */
@Singleton
class ConnectionRepository @Inject constructor(
    private val webSocketClient: DeviceWebSocketClient,
    private val connectionProfileStore: ConnectionProfileStore,
    private val secureTokenStore: SecureTokenStore,
    private val queuedEventDao: QueuedEventDao,
    private val pairingTokenClient: PairingTokenClient,
    private val dispatcherProvider: DispatcherProvider,
) {
    private val _state = MutableStateFlow(ConnectionState())
    val state: StateFlow<ConnectionState> = _state.asStateFlow()

    private val repositoryScope by lazy { CoroutineScope(SupervisorJob() + dispatcherProvider.io) }
    private var sessionJob: Job? = null

    // ---- state transitions (unit-testable in isolation) --------------------

    fun onConnecting(deviceId: String, mode: ConnectionMode) {
        _state.update {
            it.copy(status = ConnectionStatus.CONNECTING, deviceId = deviceId, connectionMode = mode, lastError = null)
        }
    }

    fun onRegistering() {
        _state.update { it.copy(status = ConnectionStatus.REGISTERING) }
    }

    fun onRegistered(session: SessionInfo, nowEpochMs: Long = System.currentTimeMillis()) {
        _state.update {
            it.copy(
                status = ConnectionStatus.CONNECTED,
                session = session,
                sessionStartedAtEpochMs = nowEpochMs,
                sessionStoppedAtEpochMs = null,
                sessionDurationMs = null,
                lastConnectionAtEpochMs = nowEpochMs,
                lastError = null,
            )
        }
    }

    fun onRegistrationRejected(reason: String?) {
        _state.update { it.copy(status = ConnectionStatus.REJECTED, session = null, lastError = reason) }
    }

    fun onHeartbeatSent(nowEpochMs: Long = System.currentTimeMillis()) {
        _state.update { it.copy(lastHeartbeatAtEpochMs = nowEpochMs) }
    }

    fun onSyncCompleted(nowEpochMs: Long = System.currentTimeMillis()) {
        _state.update { it.copy(lastSyncAtEpochMs = nowEpochMs) }
    }

    fun onQueueSizeChanged(size: Int) {
        _state.update { it.copy(queueSize = size) }
    }

    fun onDisconnected(error: String? = null, nowEpochMs: Long = System.currentTimeMillis()) {
        _state.update { current ->
            val duration = current.sessionStartedAtEpochMs?.let { nowEpochMs - it }
            current.copy(
                status = if (error != null) ConnectionStatus.RECONNECTING else ConnectionStatus.DISCONNECTED,
                session = null,
                sessionStoppedAtEpochMs = nowEpochMs,
                sessionDurationMs = duration ?: current.sessionDurationMs,
                lastError = error,
            )
        }
    }

    fun reset() {
        _state.value = ConnectionState()
    }

    // ---- queue depth ---------------------------------------------------------

    suspend fun refreshQueueSize() {
        onQueueSizeChanged(queuedEventDao.activeCount())
    }

    // ---- live socket wiring ---------------------------------------------------

    /** The persistent, once-generated device id (Module 1). */
    suspend fun deviceId(): String = connectionProfileStore.getOrCreateDeviceId()

    /**
     * Convenience entry point for `domain.RegisterDevice`: assembles
     * [DeviceIdentity] from `android.os.Build` + the persistent device id,
     * fetches a fresh pairing token from the dev-only REST endpoint, then
     * opens the session via [connect]. [capabilities] should come from
     * `core.permissions.CapabilityManager`'s current snapshot.
     */
    suspend fun registerAndConnect(appVersion: String, capabilities: List<ProtocolCapability>): AppResult<Unit> {
        val profile = connectionProfileStore.profile.first()
        val identity = DeviceIdentity(
            deviceId = deviceId(),
            deviceName = "${Build.MANUFACTURER} ${Build.MODEL}",
            manufacturer = Build.MANUFACTURER ?: "unknown",
            model = Build.MODEL ?: "unknown",
            androidVersion = Build.VERSION.RELEASE ?: "unknown",
            appVersion = appVersion,
            abi = Build.SUPPORTED_ABIS?.firstOrNull() ?: "unknown",
        )
        return when (val tokenResult = pairingTokenClient.fetchPairingToken(profile.restBaseUrl())) {
            is AppResult.Success -> {
                connect(identity, tokenResult.value, capabilities)
                AppResult.success(Unit)
            }
            is AppResult.Failure -> tokenResult
        }
    }

    /**
     * Opens a session against the configured [ConnectionProfileStore]
     * profile: connects the socket, and on open sends the `register` frame
     * built from [identity]/[pairingToken]/[capabilities]. Call
     * [domain.RegisterDevice][com.cognitiveclone.phone.domain] to assemble
     * those from device APIs + `CapabilityManager` — this method only owns
     * socket lifecycle + protocol framing.
     */
    suspend fun connect(identity: DeviceIdentity, pairingToken: String, capabilities: List<ProtocolCapability>) {
        val profile = connectionProfileStore.profile.first()
        onConnecting(identity.deviceId, profile.mode)

        sessionJob?.cancel()
        sessionJob = repositoryScope.launch {
            webSocketClient.connect(profile.webSocketUrl()).collect { event ->
                when (event) {
                    is SocketEvent.Opened -> {
                        onRegistering()
                        webSocketClient.sendRegister(
                            RegisterFrame(
                                deviceId = identity.deviceId,
                                deviceName = identity.deviceName,
                                manufacturer = identity.manufacturer,
                                model = identity.model,
                                androidVersion = identity.androidVersion,
                                appVersion = identity.appVersion,
                                abi = identity.abi,
                                connectionMode = profile.mode,
                                pairingToken = pairingToken,
                                capabilities = capabilities,
                            ),
                        )
                    }
                    is SocketEvent.Frame -> handleInboundFrame(event.frame)
                    is SocketEvent.Closing -> Unit
                    is SocketEvent.Closed -> onDisconnected()
                    is SocketEvent.Failed -> onDisconnected(event.throwable.message ?: "socket failure")
                }
            }
        }
    }

    /** Sends an already-built `event` frame directly over the live socket (fast path; bypasses the queue). */
    fun sendEventFrameNow(frame: com.cognitiveclone.phone.core.model.protocol.EventFrame): Boolean =
        webSocketClient.sendEvent(frame)

    /** Sends a `command_ack` frame in response to a received [InboundFrame.Command]. */
    fun sendCommandAck(frame: com.cognitiveclone.phone.core.model.protocol.CommandAckFrame): Boolean =
        webSocketClient.sendCommandAck(frame)

    /** Sends a `heartbeat` frame and records [onHeartbeatSent]. */
    fun sendHeartbeat(queueSize: Int) {
        val session = _state.value.session ?: return
        val deviceId = _state.value.deviceId ?: return
        val sent = webSocketClient.sendHeartbeat(
            com.cognitiveclone.phone.core.model.protocol.HeartbeatFrame(
                deviceId = deviceId,
                sessionId = session.sessionId,
                sessionToken = session.sessionToken,
                timestamp = java.time.Instant.now().toString(),
                queueSize = queueSize,
            ),
        )
        if (sent) onHeartbeatSent()
    }

    fun disconnect() {
        sessionJob?.cancel()
        sessionJob = null
        webSocketClient.close()
        onDisconnected()
    }

    private fun handleInboundFrame(frame: InboundFrame) {
        when (frame) {
            is InboundFrame.RegistrationAck -> {
                val ack = frame.frame
                val sessionId = ack.sessionId
                val sessionToken = ack.sessionToken
                if (ack.accepted && sessionId != null && sessionToken != null) {
                    secureTokenStore.setSessionToken(sessionToken)
                    onRegistered(
                        SessionInfo(
                            sessionId = sessionId,
                            sessionToken = sessionToken,
                            serverTime = ack.serverTime.orEmpty(),
                            deviceId = _state.value.deviceId.orEmpty(),
                        ),
                    )
                } else {
                    onRegistrationRejected(ack.reason)
                }
            }
            is InboundFrame.EventAck, is InboundFrame.Command, is InboundFrame.Unknown -> Unit
        }
    }
}
