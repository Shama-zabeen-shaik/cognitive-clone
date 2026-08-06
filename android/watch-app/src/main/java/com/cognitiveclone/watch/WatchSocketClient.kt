package com.cognitiveclone.watch

import android.content.Context
import android.os.Handler
import android.os.Looper
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.util.concurrent.TimeUnit
import kotlin.math.min

class WatchSocketClient(
    context: Context,
    private val deviceId: String,
    endpoints: List<String>,
    private val ppgSensorInfo: PpgSensorInfo?,
    private val processedHeartRateAvailable: Boolean,
    private val listener: Listener,
) {
    interface Listener {
        fun onConnectionState(state: ConnectionState)
        fun onCommand(command: JSONObject)
        fun onQueueSizeChanged(size: Int)
    }

    enum class ConnectionState { DISCONNECTED, CONNECTING, REGISTERING, LIVE }

    private val preferences = context.getSharedPreferences("watch_transport", Context.MODE_PRIVATE)
    private val client = OkHttpClient.Builder()
        .pingInterval(20, TimeUnit.SECONDS)
        .retryOnConnectionFailure(true)
        .build()
    private val handler = Handler(Looper.getMainLooper())
    private val lock = Any()
    private val endpoints = endpoints.distinct()
    private var socket: WebSocket? = null
    private var sessionId: String? = null
    private var sessionToken: String? = null
    private var stopped = false
    private var retryAttempt = 0
    private var endpointIndex = 0
    private var clockOffsetMs = 0L
    private val queue = loadQueue()

    val queueSize: Int get() = synchronized(lock) { queue.size }
    val isLive: Boolean get() = synchronized(lock) { sessionId != null && sessionToken != null }

    fun connect() {
        stopped = false
        synchronized(lock) {
            if (socket != null) return
            listener.onConnectionState(ConnectionState.CONNECTING)
            val request = Request.Builder().url(endpoints[endpointIndex % endpoints.size]).build()
            socket = client.newWebSocket(request, SocketListener())
        }
    }

    fun stop() {
        stopped = true
        handler.removeCallbacksAndMessages(null)
        synchronized(lock) {
            socket?.close(1000, "watch service stopped")
            socket = null
            sessionId = null
            sessionToken = null
        }
        listener.onConnectionState(ConnectionState.DISCONNECTED)
    }

    fun enqueueFeature(template: JSONObject) {
        synchronized(lock) {
            queue.add(template)
            while (queue.size > MAX_QUEUE_SIZE) queue.removeAt(0)
            persistQueue()
            listener.onQueueSizeChanged(queue.size)
            drainLocked()
        }
    }

    fun sendHeartbeat(batteryLevel: Double?) {
        synchronized(lock) {
            val sid = sessionId ?: return
            val token = sessionToken ?: return
            socket?.send(
                WatchProtocol.heartbeat(
                    deviceId, sid, token, queue.size, batteryLevel, clockOffsetMs
                ).toString()
            )
        }
    }

    fun sendCommandAck(commandId: String, status: String, detail: String? = null) {
        synchronized(lock) {
            val sid = sessionId ?: return
            val token = sessionToken ?: return
            socket?.send(
                WatchProtocol.commandAck(
                    commandId, deviceId, sid, token, status, detail, clockOffsetMs
                ).toString()
            )
        }
    }

    private fun drainLocked() {
        val sid = sessionId ?: return
        val token = sessionToken ?: return
        val activeSocket = socket ?: return
        queue.take(DRAIN_BATCH_SIZE).forEach { template ->
            activeSocket.send(
                WatchProtocol.authorize(template, sid, token, clockOffsetMs).toString()
            )
        }
    }

    private fun acknowledge(eventId: String) {
        synchronized(lock) {
            val index = queue.indexOfFirst { it.optString("eventId") == eventId }
            if (index >= 0) {
                queue.removeAt(index)
                persistQueue()
                listener.onQueueSizeChanged(queue.size)
            }
            drainLocked()
        }
    }

    private fun scheduleReconnect() {
        if (stopped) return
        val delay = min(30_000L, 1_000L shl min(retryAttempt, 5))
        retryAttempt += 1
        handler.postDelayed({ connect() }, delay)
    }

    private fun loadQueue(): MutableList<JSONObject> {
        val raw = preferences.getString(QUEUE_KEY, "[]") ?: "[]"
        return runCatching {
            val array = JSONArray(raw)
            MutableList(array.length()) { index -> array.getJSONObject(index) }
        }.getOrDefault(mutableListOf())
    }

    private fun persistQueue() {
        val array = JSONArray()
        queue.forEach(array::put)
        preferences.edit().putString(QUEUE_KEY, array.toString()).apply()
    }

    private inner class SocketListener : WebSocketListener() {
        override fun onOpen(webSocket: WebSocket, response: Response) {
            listener.onConnectionState(ConnectionState.REGISTERING)
            webSocket.send(
                WatchProtocol.registration(deviceId, ppgSensorInfo, processedHeartRateAvailable).toString()
            )
        }

        override fun onMessage(webSocket: WebSocket, text: String) {
            val frame = runCatching { JSONObject(text) }.getOrNull() ?: return
            when (frame.optString("type")) {
                "watch_registration_ack" -> {
                    if (!frame.optBoolean("accepted", false)) {
                        listener.onConnectionState(ConnectionState.DISCONNECTED)
                        webSocket.close(4401, frame.optString("reason", "registration rejected"))
                        return
                    }
                    synchronized(lock) {
                        sessionId = frame.getString("sessionId")
                        sessionToken = frame.getString("sessionToken")
                        clockOffsetMs = runCatching {
                            Instant.parse(frame.getString("serverTime")).toEpochMilli() -
                                System.currentTimeMillis()
                        }.getOrDefault(0L)
                        retryAttempt = 0
                        drainLocked()
                    }
                    listener.onConnectionState(ConnectionState.LIVE)
                }
                "watch_feature_ack" -> acknowledge(frame.optString("eventId"))
                "watch_command" -> listener.onCommand(frame)
            }
        }

        override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
            // A server-initiated close first arrives here. Acknowledge it so
            // OkHttp completes the close lifecycle, then reconnect exactly once.
            webSocket.close(code, reason)
            disconnected(webSocket)
        }

        override fun onClosed(webSocket: WebSocket, code: Int, reason: String) = disconnected(webSocket)
        override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) = disconnected(webSocket)

        private fun disconnected(webSocket: WebSocket) {
            val wasCurrent = synchronized(lock) {
                if (socket !== webSocket) {
                    false
                } else {
                    socket = null
                    true
                }
            }
            if (!wasCurrent) return
            synchronized(lock) {
                sessionId = null
                sessionToken = null
                endpointIndex = (endpointIndex + 1) % endpoints.size
            }
            listener.onConnectionState(ConnectionState.DISCONNECTED)
            scheduleReconnect()
        }
    }

    companion object {
        private const val QUEUE_KEY = "pending_feature_events"
        private const val MAX_QUEUE_SIZE = 500
        private const val DRAIN_BATCH_SIZE = 20
    }
}
