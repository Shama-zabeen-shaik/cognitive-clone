package com.cognitiveclone.phone.data

import android.os.Build
import com.cognitiveclone.phone.core.common.AppError
import com.cognitiveclone.phone.core.common.AppResult
import com.cognitiveclone.phone.core.common.DispatcherProvider
import com.cognitiveclone.phone.core.common.ReconnectBackoff
import com.cognitiveclone.phone.core.database.QueuedEventDao
import com.cognitiveclone.phone.core.model.domain.ConnectionMode
import com.cognitiveclone.phone.core.model.domain.ConnectionState
import com.cognitiveclone.phone.core.model.domain.ConnectionStatus
import com.cognitiveclone.phone.core.model.domain.DeviceIdentity
import com.cognitiveclone.phone.core.model.domain.SessionInfo
import com.cognitiveclone.phone.core.model.protocol.CommandFrame
import com.cognitiveclone.phone.core.model.protocol.EventAckStatus
import com.cognitiveclone.phone.core.model.protocol.EventBatchFrame
import com.cognitiveclone.phone.core.model.protocol.InboundFrame
import com.cognitiveclone.phone.core.model.protocol.ProtocolCapability
import com.cognitiveclone.phone.core.model.protocol.RegisterFrame
import com.cognitiveclone.phone.core.network.BluetoothDeviceClient
import com.cognitiveclone.phone.core.network.ConnectionProfile
import com.cognitiveclone.phone.core.network.ConnectionProfileStore
import com.cognitiveclone.phone.core.network.DeviceTransport
import com.cognitiveclone.phone.core.network.DeviceWebSocketClient
import com.cognitiveclone.phone.core.network.PairingTokenClient
import com.cognitiveclone.phone.core.network.SecureTokenStore
import com.cognitiveclone.phone.core.network.SocketEvent
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Module 1 (state) + Module 11 (reliable delivery) — the single source of
 * truth for the phone's connection to the laptop backend: device identity,
 * session lifecycle timestamps, queue depth, and the actual reconnect/
 * heartbeat/queue-drain loops, all driving one observable
 * [StateFlow]<[ConnectionState]>.
 *
 * The state machine is deliberately split from socket I/O: every `on*`
 * function is a pure state transition driven by an event, so it can be unit
 * tested by calling it directly (see `ConnectionRepositoryTest`) without a
 * live WebSocket. [connect] wires those transitions to a real
 * [DeviceWebSocketClient] session and keeps retrying (exponential backoff +
 * full jitter, [ReconnectBackoff]) until [disconnect] is explicitly called.
 */
@Singleton
class ConnectionRepository @Inject constructor(
    private val webSocketClient: DeviceWebSocketClient,
    private val bluetoothClient: BluetoothDeviceClient,
    private val connectionProfileStore: ConnectionProfileStore,
    private val secureTokenStore: SecureTokenStore,
    private val queuedEventDao: QueuedEventDao,
    private val eventQueueRepository: EventQueueRepository,
    private val sessionFeatureAggregatorHolder: SessionFeatureAggregatorHolder,
    private val pairingTokenClient: PairingTokenClient,
    private val dispatcherProvider: DispatcherProvider,
) {
    private val _state = MutableStateFlow(ConnectionState())
    val state: StateFlow<ConnectionState> = _state.asStateFlow()

    private val _commands = MutableSharedFlow<CommandFrame>(extraBufferCapacity = 16)

    /**
     * Every `command` frame received from the server, for whatever
     * app-lifecycle-scoped observer wires it to `domain.HandleCommand` (a
     * later pass — this repository only owns socket I/O and protocol
     * framing, not where in the app that subscription lives).
     */
    val commands: SharedFlow<CommandFrame> = _commands.asSharedFlow()

    private val repositoryScope by lazy { CoroutineScope(SupervisorJob() + dispatcherProvider.io) }
    private var sessionJob: Job? = null

    /** The transport currently in use for the active (or most recent) session. */
    @Volatile private var activeTransport: DeviceTransport? = null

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
        sessionFeatureAggregatorHolder.startSessionIfNeeded(nowEpochMs)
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
     * then opens the session via [connect].
     *
     * **Bluetooth mode**: skips the HTTP pairing-token fetch entirely —
     * the OS-level Bluetooth pairing already authenticates the connection,
     * so we use the well-known [BLUETOOTH_PAIRING_TOKEN] that the server
     * accepts for `connection_mode = bluetooth`.
     *
     * **USB/WiFi mode**: fetches a fresh pairing token from the dev-only
     * REST endpoint (`GET /api/v1/devices/pairing-token`).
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

        val pairingToken = if (profile.mode == ConnectionMode.BLUETOOTH) {
            // Bluetooth pairing is authenticated at the OS level; no HTTP call needed.
            BLUETOOTH_PAIRING_TOKEN
        } else {
            when (val tokenResult = pairingTokenClient.fetchPairingToken(profile.restBaseUrl())) {
                is AppResult.Success -> tokenResult.value
                is AppResult.Failure -> return tokenResult
            }
        }

        connect(identity, pairingToken, capabilities)
        return AppResult.success(Unit)
    }

    /**
     * Opens a session against the configured [ConnectionProfileStore]
     * profile: connects the socket, sends the `register` frame built from
     * [identity]/[pairingToken]/[capabilities] once open, and keeps
     * retrying with [ReconnectBackoff] on every disconnect/failure until
     * [disconnect] is called. Call
     * [domain.RegisterDevice][com.cognitiveclone.phone.domain] to assemble
     * [identity]/capabilities from device APIs + `CapabilityManager` — this
     * method only owns socket lifecycle + protocol framing + retry policy.
     */
    suspend fun connect(identity: DeviceIdentity, pairingToken: String, capabilities: List<ProtocolCapability>) {
        val profile = connectionProfileStore.profile.first()
        onConnecting(identity.deviceId, profile.mode)

        sessionJob?.cancel()
        sessionJob = repositoryScope.launch {
            var attempt = 0
            while (isActive) {
                runCatching { runConnectionSession(profile, identity, pairingToken, capabilities) }
                if (!isActive) break
                val delayMs = ReconnectBackoff.nextDelayMs(attempt)
                attempt++
                delay(delayMs)
            }
        }
    }

    /** Selects the right [DeviceTransport] for [profile] and returns the endpoint string to pass to [DeviceTransport.connect]. */
    private fun transportAndEndpoint(profile: ConnectionProfile): Pair<DeviceTransport, String> =
        when (profile.mode) {
            ConnectionMode.BLUETOOTH -> {
                val address = profile.bluetoothAddress
                    ?: error("ConnectionMode is BLUETOOTH but no bluetoothAddress is configured in ConnectionProfile")
                bluetoothClient to address
            }
            else -> webSocketClient to profile.webSocketUrl()
        }

    /** One connect-register-collect cycle; returns (normally or via a caught exception in [connect]'s loop) once the socket closes, so the caller can back off and retry. */
    private suspend fun runConnectionSession(
        profile: ConnectionProfile,
        identity: DeviceIdentity,
        pairingToken: String,
        capabilities: List<ProtocolCapability>,
    ) = coroutineScope {
        val (transport, endpoint) = transportAndEndpoint(profile)
        activeTransport = transport

        val backgroundJob = launch {
            while (isActive) {
                delay(HEARTBEAT_INTERVAL_MS)
                if (_state.value.status == ConnectionStatus.CONNECTED) {
                    sendHeartbeat(eventQueueRepository.activeQueueSize())
                    drainQueue()
                }
            }
        }
        try {
            transport.connect(endpoint).collect { event ->
                when (event) {
                    is SocketEvent.Opened -> {
                        onRegistering()
                        transport.sendRegister(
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
        } finally {
            backgroundJob.cancel()
        }
    }

    /**
     * Sends every PENDING/SENT-but-unacked queued event as `event_batch`
     * frames (Module 11 "batch synchronization"), in bounded chunks so a
     * large offline backlog doesn't produce one enormous frame. Rows are
     * marked SENT here; [handleInboundFrame]'s per-event acks are what
     * actually mark them ACKED once the server confirms.
     */
    private suspend fun drainQueue(replaySent: Boolean = false) {
        if (_state.value.session == null) return
        val transport = activeTransport ?: return
        var totalSent = 0
        var replayCursor = -1L
        while (true) {
            val session = _state.value.session ?: break
            val batch = if (replaySent) {
                eventQueueRepository.nextReplayBatch(
                    afterSequenceNumber = replayCursor,
                    limit = EVENT_BATCH_SIZE,
                )
            } else {
                eventQueueRepository.nextBatch(limit = EVENT_BATCH_SIZE)
            }
            if (batch.isEmpty()) break
            val frames = batch.map { eventQueueRepository.toEventFrame(it, session.sessionId, session.sessionToken) }
            if (!transport.sendEventBatch(EventBatchFrame(events = frames))) break
            batch.forEach { eventQueueRepository.markSent(it.eventId) }
            totalSent += batch.size
            if (replaySent) replayCursor = batch.last().sequenceNumber
            if (batch.size < EVENT_BATCH_SIZE) break
        }
        if (totalSent > 0) onSyncCompleted()
        refreshQueueSize()
    }

    /** Sends an already-built `event` frame directly over the live socket (fast path; bypasses the queue). */
    fun sendEventFrameNow(frame: com.cognitiveclone.phone.core.model.protocol.EventFrame): Boolean =
        activeTransport?.sendEvent(frame) ?: false

    /** Sends a `command_ack` frame in response to a received [InboundFrame.Command]. */
    fun sendCommandAck(frame: com.cognitiveclone.phone.core.model.protocol.CommandAckFrame): Boolean =
        activeTransport?.sendCommandAck(frame) ?: false

    /** Sends a `heartbeat` frame and records [onHeartbeatSent]. */
    fun sendHeartbeat(queueSize: Int) {
        val session = _state.value.session ?: return
        val deviceId = _state.value.deviceId ?: return
        val transport = activeTransport ?: return
        val sent = transport.sendHeartbeat(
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
        activeTransport?.close()
        activeTransport = null
        onDisconnected()
        sessionFeatureAggregatorHolder.endSession()
    }

    private suspend fun handleInboundFrame(frame: InboundFrame) {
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
                    // A fresh (or renewed, post-reconnect) session is exactly
                    // when anything queued while disconnected needs flushing.
                    drainQueue(replaySent = true)
                } else {
                    onRegistrationRejected(ack.reason)
                }
            }
            is InboundFrame.EventAck -> {
                val ack = frame.frame
                when (ack.status) {
                    EventAckStatus.ACCEPTED, EventAckStatus.DUPLICATE -> eventQueueRepository.markAcked(ack.eventId)
                    // Left PENDING on REJECTED (bad/stale session) rather than
                    // retried in place -- the next successful registration's
                    // drainQueue() call will resend it under a valid session.
                    EventAckStatus.REJECTED -> Unit
                }
                refreshQueueSize()
            }
            is InboundFrame.Command -> _commands.emit(frame.frame)
            is InboundFrame.Unknown -> Unit
        }
    }

    companion object {
        private const val HEARTBEAT_INTERVAL_MS = 30_000L
        private const val EVENT_BATCH_SIZE = 50

        /**
         * Well-known pairing token used for Bluetooth RFCOMM connections.
         * The OS-level Bluetooth pairing already authenticates the device,
         * so this token is just a protocol formality. Must match
         * `BLUETOOTH_PAIRING_TOKEN` in `device_channel.py` on the laptop.
         */
        const val BLUETOOTH_PAIRING_TOKEN = "bluetooth-rfcomm-trusted"
    }
}
