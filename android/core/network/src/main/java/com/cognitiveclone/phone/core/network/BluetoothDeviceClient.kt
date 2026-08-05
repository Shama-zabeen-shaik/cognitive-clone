package com.cognitiveclone.phone.core.network

import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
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
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Bluetooth Classic RFCOMM implementation of [DeviceTransport].
 *
 * Connects to the laptop's Bluetooth adapter using the standard Serial Port
 * Profile (SPP) UUID. The laptop must be running the Seventh Sense backend
 * with the Bluetooth bridge enabled (`SEVENTH_SENSE_BLUETOOTH_ENABLED=true`
 * in its `.env`).
 *
 * Wire protocol is identical to the WebSocket channel: newline-delimited
 * JSON frames (one frame per line), same types as
 * `schemas/android/*.schema.json`. This means [ConnectionRepository] can
 * switch transports without touching any protocol logic.
 *
 * **Permissions required** (declared in `app/AndroidManifest.xml`):
 * - API ≥ 31: `BLUETOOTH_CONNECT` (runtime), `BLUETOOTH_SCAN` (runtime)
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
     * Opens an RFCOMM connection to the device at [macAddress] and returns a
     * cold [Flow] of [SocketEvent]s. The connection lives for as long as the
     * flow is collected; cancelling the collector closes the socket.
     *
     * [macAddress] must be a valid Bluetooth MAC address in the form
     * `"AA:BB:CC:DD:EE:FF"` (the laptop's Bluetooth adapter address, shown
     * by `bluetoothctl show` on Linux or Device Manager on Windows).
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
            device.createRfcommSocketToServiceRecord(SPP_UUID)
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

    companion object {
        /**
         * Standard Serial Port Profile (SPP) UUID — the same UUID the laptop's
         * Python RFCOMM server advertises via `bluetooth.advertise_service()`.
         */
        val SPP_UUID: UUID = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB")
    }
}
