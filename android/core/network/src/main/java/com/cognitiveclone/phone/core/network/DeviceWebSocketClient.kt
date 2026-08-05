package com.cognitiveclone.phone.core.network

import com.cognitiveclone.phone.core.model.protocol.CommandAckFrame
import com.cognitiveclone.phone.core.model.protocol.EventBatchFrame
import com.cognitiveclone.phone.core.model.protocol.EventFrame
import com.cognitiveclone.phone.core.model.protocol.HeartbeatFrame
import com.cognitiveclone.phone.core.model.protocol.InboundFrame
import com.cognitiveclone.phone.core.model.protocol.ProtocolJson
import com.cognitiveclone.phone.core.model.protocol.RegisterFrame
import com.cognitiveclone.phone.core.model.protocol.decodeInboundFrame
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import javax.inject.Inject

/** One event out of the device channel's lifecycle, surfaced as a cold [Flow]. */
sealed interface SocketEvent {
    data object Opened : SocketEvent
    data class Frame(val frame: InboundFrame) : SocketEvent
    data class Closing(val code: Int, val reason: String) : SocketEvent
    data class Closed(val code: Int, val reason: String) : SocketEvent
    data class Failed(val throwable: Throwable) : SocketEvent
}

/**
 * WebSocket implementation of [DeviceTransport] (USB/ADB-reverse and Wi-Fi
 * modes). [connect] returns a cold [Flow] of [SocketEvent]s; the underlying
 * connection lives for as long as that flow is collected (closed automatically
 * on cancellation via [awaitClose]).
 *
 * This class only speaks the wire protocol — reconnect/backoff policy,
 * offline queue draining, and heartbeats-on-a-timer belong to
 * `data.ConnectionRepository`, which is the next layer up.
 */
class DeviceWebSocketClient @Inject constructor(private val okHttpClient: OkHttpClient) : DeviceTransport {

    @Volatile
    private var webSocket: WebSocket? = null

    override fun connect(url: String): Flow<SocketEvent> = callbackFlow {
        val request = Request.Builder().url(url).build()
        val listener = object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                trySend(SocketEvent.Opened)
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                trySend(SocketEvent.Frame(decodeInboundFrame(text)))
            }

            override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
                trySend(SocketEvent.Closing(code, reason))
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                trySend(SocketEvent.Closed(code, reason))
                close()
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                trySend(SocketEvent.Failed(t))
                close(t)
            }
        }

        webSocket = okHttpClient.newWebSocket(request, listener)

        awaitClose {
            webSocket?.close(NORMAL_CLOSURE_CODE, "client closing")
            webSocket = null
        }
    }

    override fun sendRegister(frame: RegisterFrame): Boolean = send(ProtocolJson.encodeToString(RegisterFrame.serializer(), frame))

    override fun sendEvent(frame: EventFrame): Boolean = send(ProtocolJson.encodeToString(EventFrame.serializer(), frame))

    override fun sendEventBatch(frame: EventBatchFrame): Boolean =
        send(ProtocolJson.encodeToString(EventBatchFrame.serializer(), frame))

    override fun sendHeartbeat(frame: HeartbeatFrame): Boolean = send(ProtocolJson.encodeToString(HeartbeatFrame.serializer(), frame))

    override fun sendCommandAck(frame: CommandAckFrame): Boolean =
        send(ProtocolJson.encodeToString(CommandAckFrame.serializer(), frame))

    override fun close(code: Int = NORMAL_CLOSURE_CODE, reason: String = "client closing") {
        webSocket?.close(code, reason)
        webSocket = null
    }

    private fun send(text: String): Boolean = webSocket?.send(text) ?: false

    companion object {
        const val NORMAL_CLOSURE_CODE = DeviceTransport.NORMAL_CLOSURE_CODE
    }
}
