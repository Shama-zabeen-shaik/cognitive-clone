package com.cognitiveclone.phone.core.network

import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothSocket
import android.content.Context
import android.os.Build
import com.cognitiveclone.phone.core.model.protocol.CommandAckFrame
import com.cognitiveclone.phone.core.model.protocol.EventBatchFrame
import com.cognitiveclone.phone.core.model.protocol.EventFrame
import com.cognitiveclone.phone.core.model.protocol.HeartbeatFrame
import com.cognitiveclone.phone.core.model.protocol.ProtocolJson
import com.cognitiveclone.phone.core.model.protocol.RegisterFrame
import com.cognitiveclone.phone.core.model.protocol.decodeInboundFrame
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import java.io.BufferedWriter
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Bluetooth Classic RFCOMM implementation of [DeviceTransport].
 *
 * Connects to the laptop's Bluetooth adapter on a **fixed RFCOMM channel**
 * ([RFCOMM_CHANNEL] = 4) using Android's hidden `createRfcommSocket(int)`
 * method via reflection. This bypasses SDP service discovery, so the laptop
 * backend does not need pybluez — it uses Python's built-in `socket` module
 * with `AF_BTH` / `BTPROTO_RFCOMM` bound to the same channel number.
 *
 * Wire protocol is identical to the WebSocket channel: newline-delimited
 * JSON frames (one frame per line), same types as
 * the JSON schemas under `schemas/android`. This means [ConnectionRepository] can
 * switch transports without touching any protocol logic.
 *
 * **Permissions required** (declared in `app/AndroidManifest.xml`):
 * - API ≥ 31: `BLUETOOTH_CONNECT` (runtime)
 * - API < 31: `BLUETOOTH`, `BLUETOOTH_ADMIN` (install-time)
 *
 * The [connect] call is annotated `@SuppressLint("MissingPermission")` because
 * permission checks are the caller's responsibility (enforced by
 * `core:permissions` / `CapabilityManager` before this transport is selected).
 */
@Singleton
class BluetoothDeviceClient @Inject constructor(
    @ApplicationContext private val context: Context,
) : DeviceTransport {

    @Volatile private var btSocket: BluetoothSocket? = null
    @Volatile private var writer: BufferedWriter? = null

    /**
     * Opens an RFCOMM connection to the device at [endpoint] (MAC address,
     * e.g. `"AA:BB:CC:DD:EE:FF"`) on [RFCOMM_CHANNEL] and returns a cold
     * [Flow] of [SocketEvent]s. The connection lives for as long as the flow
     * is collected; cancelling the collector closes the socket.
     *
     * Uses reflection to call the hidden `BluetoothDevice.createRfcommSocket(int)`
     * method, which connects on a fixed channel without SDP lookup — matching
     * the laptop backend's `socket.bind(("", RFCOMM_CHANNEL))`.
     */
    @SuppressLint("MissingPermission")
    override fun connect(endpoint: String): Flow<SocketEvent> = callbackFlow {
        val adapter = bluetoothAdapter()
        if (adapter == null || !adapter.isEnabled) {
            trySend(SocketEvent.Failed(IllegalStateException("Bluetooth is not available or not enabled")))
            close()
            return@callbackFlow
        }

        val device = try {
            adapter.getRemoteDevice(endpoint)
        } catch (e: IllegalArgumentException) {
            trySend(SocketEvent.Failed(IllegalArgumentException("Invalid Bluetooth MAC address: $endpoint", e)))
            close(e)
            return@callbackFlow
        }

        val socket = try {
            createRfcommSocket(device, RFCOMM_CHANNEL)
        } catch (e: Exception) {
            trySend(SocketEvent.Failed(e))
            close(e)
            return@callbackFlow
        }
        btSocket = socket

        // Connect + read loop on IO dispatcher (both are blocking calls).
        launch(Dispatchers.IO) {
            try {
                // Cancel discovery to avoid slowing down the connection.
                adapter.cancelDiscovery()
                socket.connect()

                val w = socket.outputStream.bufferedWriter(Charsets.UTF_8)
                writer = w
                trySend(SocketEvent.Opened)

                val reader = socket.inputStream.bufferedReader(Charsets.UTF_8)
                while (isActive) {
                    val line = reader.readLine() ?: break   // null = stream closed
                    if (line.isNotBlank()) {
                        trySend(SocketEvent.Frame(decodeInboundFrame(line)))
                    }
                }
                trySend(SocketEvent.Closed(DeviceTransport.NORMAL_CLOSURE_CODE, "stream ended"))
                close()
            } catch (e: Exception) {
                if (isActive) {
                    trySend(SocketEvent.Failed(e))
                    close(e)
                }
            }
        }

        awaitClose {
            writer = null
            btSocket?.close()
            btSocket = null
        }
    }

    override fun sendRegister(frame: RegisterFrame): Boolean =
        sendText(ProtocolJson.encodeToString(RegisterFrame.serializer(), frame))

    override fun sendEvent(frame: EventFrame): Boolean =
        sendText(ProtocolJson.encodeToString(EventFrame.serializer(), frame))

    override fun sendEventBatch(frame: EventBatchFrame): Boolean =
        sendText(ProtocolJson.encodeToString(EventBatchFrame.serializer(), frame))

    override fun sendHeartbeat(frame: HeartbeatFrame): Boolean =
        sendText(ProtocolJson.encodeToString(HeartbeatFrame.serializer(), frame))

    override fun sendCommandAck(frame: CommandAckFrame): Boolean =
        sendText(ProtocolJson.encodeToString(CommandAckFrame.serializer(), frame))

    override fun close(code: Int, reason: String) {
        writer = null
        btSocket?.close()
        btSocket = null
    }

    // ---- helpers ------------------------------------------------------------

    private fun sendText(text: String): Boolean = try {
        writer?.write(text + "\n")
        writer?.flush()
        true
    } catch (e: Exception) {
        false
    }

    private fun bluetoothAdapter(): BluetoothAdapter? =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            (context.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager)?.adapter
        } else {
            @Suppress("DEPRECATION")
            BluetoothAdapter.getDefaultAdapter()
        }

    /**
     * Creates an RFCOMM socket on a fixed channel via reflection.
     * `BluetoothDevice.createRfcommSocket(int)` is a hidden API but is
     * stable across all Android versions and widely used as a fallback when
     * SDP lookup is unavailable or unreliable.
     */
    private fun createRfcommSocket(device: BluetoothDevice, channel: Int): BluetoothSocket {
        val method = device.javaClass.getMethod("createRfcommSocket", Int::class.java)
        return method.invoke(device, channel) as BluetoothSocket
    }

    companion object {
        /**
         * Fixed RFCOMM channel — must match `RFCOMM_CHANNEL` in
         * `bluetooth_bridge.py` on the laptop backend.
         */
        const val RFCOMM_CHANNEL = 4
    }
}
