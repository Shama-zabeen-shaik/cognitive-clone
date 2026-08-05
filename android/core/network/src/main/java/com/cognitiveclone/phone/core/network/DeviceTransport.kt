package com.cognitiveclone.phone.core.network

import com.cognitiveclone.phone.core.model.protocol.CommandAckFrame
import com.cognitiveclone.phone.core.model.protocol.EventBatchFrame
import com.cognitiveclone.phone.core.model.protocol.EventFrame
import com.cognitiveclone.phone.core.model.protocol.HeartbeatFrame
import com.cognitiveclone.phone.core.model.protocol.RegisterFrame
import kotlinx.coroutines.flow.Flow

/**
 * Common transport abstraction for the phone ↔ laptop device channel.
 *
 * Two implementations exist:
 * - [DeviceWebSocketClient] — WebSocket over TCP/IP (USB/ADB-reverse or Wi-Fi)
 * - [BluetoothDeviceClient] — Bluetooth Classic RFCOMM (no cable required)
 *
 * [ConnectionRepository] selects the implementation at runtime based on
 * [com.cognitiveclone.phone.core.model.domain.ConnectionMode] stored in
 * [ConnectionProfile].
 */
interface DeviceTransport {

    /**
     * Opens a connection to [endpoint] and returns a cold [Flow] of
     * [SocketEvent]s. The connection lives for as long as the flow is
     * collected; cancelling the collector closes the underlying socket.
     *
     * For WebSocket: [endpoint] is the full `ws://…` URL.
     * For Bluetooth: [endpoint] is the laptop's Bluetooth MAC address.
     */
    fun connect(endpoint: String): Flow<SocketEvent>

    fun sendRegister(frame: RegisterFrame): Boolean
    fun sendEvent(frame: EventFrame): Boolean
    fun sendEventBatch(frame: EventBatchFrame): Boolean
    fun sendHeartbeat(frame: HeartbeatFrame): Boolean
    fun sendCommandAck(frame: CommandAckFrame): Boolean

    fun close(code: Int = NORMAL_CLOSURE_CODE, reason: String = "client closing")

    companion object {
        const val NORMAL_CLOSURE_CODE = 1000
    }
}
