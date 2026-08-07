package com.cognitiveclone.watch

import android.os.Handler
import android.os.Looper
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import java.util.concurrent.TimeUnit

class WatchSocketClient(
    private val endpoint: String,
    private val deviceId: String,
    private val capabilities: () -> List<SensorCapability>,
    private val onState: (String) -> Unit,
    private val onCommand: (JSONObject, (String, String) -> Unit) -> Unit,
) {
    private val client = OkHttpClient.Builder().pingInterval(15, TimeUnit.SECONDS).build()
    private val handler = Handler(Looper.getMainLooper())
    private var socket: WebSocket? = null
    private var sessionId: String? = null
    private var sessionToken: String? = null
    private var stopped = false
    private var retry = 0

    fun connect() {
        stopped = false
        onState("CONNECTING")
        socket = client.newWebSocket(Request.Builder().url(endpoint).build(), Listener())
    }

    fun stop() {
        stopped = true
        handler.removeCallbacksAndMessages(null)
        socket?.close(1000, "watch service stopped")
        socket = null
        client.dispatcher.executorService.shutdown()
    }

    fun sendSnapshot(sequence: Long, value: WatchSnapshot) {
        authorized { sid, token -> WatchProtocol.feature(deviceId, sid, token, sequence, value) }
    }

    fun sendHeartbeat(battery: Double?) {
        authorized { sid, token -> WatchProtocol.heartbeat(deviceId, sid, token, battery) }
    }

    private fun authorized(frame: (String, String) -> JSONObject): Boolean {
        val sid = sessionId ?: return false
        val token = sessionToken ?: return false
        return socket?.send(frame(sid, token).toString()) == true
    }

    private fun reconnect() {
        if (stopped) return
        sessionId = null
        sessionToken = null
        onState("OFFLINE")
        val delay = (1L shl retry.coerceAtMost(5)) * 1_000L
        retry++
        handler.postDelayed(::connect, delay)
    }

    private inner class Listener : WebSocketListener() {
        override fun onOpen(webSocket: WebSocket, response: Response) {
            socket = webSocket
            retry = 0
            onState("REGISTERING")
            webSocket.send(WatchProtocol.registration(deviceId, capabilities()).toString())
        }

        override fun onMessage(webSocket: WebSocket, text: String) {
            val message = runCatching { JSONObject(text) }.getOrNull() ?: return
            when (message.optString("type")) {
                "watch_registration_ack" -> {
                    if (!message.optBoolean("accepted")) {
                        onState("REJECTED")
                        webSocket.close(1008, message.optString("reason"))
                        return
                    }
                    sessionId = message.optString("sessionId")
                    sessionToken = message.optString("sessionToken")
                    onState("LIVE")
                }
                "watch_command" -> onCommand(message) { status, detail ->
                    val sid = sessionId ?: return@onCommand
                    val token = sessionToken ?: return@onCommand
                    webSocket.send(
                        WatchProtocol.commandAck(
                            message.optString("commandId"), deviceId, sid, token, status, detail,
                        ).toString(),
                    )
                }
            }
        }

        override fun onClosed(webSocket: WebSocket, code: Int, reason: String) = reconnect()
        override fun onFailure(webSocket: WebSocket, error: Throwable, response: Response?) = reconnect()
    }
}
