package com.cognitiveclone.phone.feature.connection

import android.annotation.SuppressLint
import android.Manifest
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognitiveclone.phone.core.model.domain.ConnectionMode
import com.cognitiveclone.phone.core.model.domain.ConnectionState
import com.cognitiveclone.phone.core.network.ConnectionProfile
import com.cognitiveclone.phone.core.network.ConnectionProfileStore
import com.cognitiveclone.phone.data.ConnectionRepository
import com.cognitiveclone.phone.domain.RegisterDevice
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import javax.inject.Inject

/** A paired Bluetooth device visible to the phone. */
data class BluetoothDeviceInfo(val name: String, val address: String)

/**
 * View model for the full connection screen (Module 1): surfaces live
 * [ConnectionState] plus the configured [ConnectionProfile] (the laptop
 * endpoint this device is set up to reach), and drives both the initial
 * connect and manual reconnect flows via [RegisterDevice].
 *
 * Also exposes [pairedBluetoothDevices] for the Bluetooth device picker:
 * a snapshot of the system's paired-device list, refreshed on demand via
 * [refreshPairedDevices]. No scan permission is required — this only reads
 * the already-paired set.
 */
@HiltViewModel
class ConnectionViewModel @Inject constructor(
    private val connectionRepository: ConnectionRepository,
    private val registerDevice: RegisterDevice,
    private val connectionProfileStore: ConnectionProfileStore,
    @ApplicationContext private val context: Context,
) : ViewModel() {

    val state: StateFlow<ConnectionState> = connectionRepository.state

    /** The configured laptop endpoint (host/port/mode/bluetoothAddress). */
    val profile: StateFlow<ConnectionProfile> = connectionProfileStore.profile.stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = ConnectionProfile(),
    )

    private val _pairedBluetoothDevices = MutableStateFlow<List<BluetoothDeviceInfo>>(emptyList())

    /**
     * Snapshot of the system's paired Bluetooth devices. Call
     * [refreshPairedDevices] to populate/refresh this list. Only populated
     * when Bluetooth is available and enabled; empty otherwise.
     */
    val pairedBluetoothDevices: StateFlow<List<BluetoothDeviceInfo>> = _pairedBluetoothDevices.asStateFlow()

    fun connect(appVersion: String) {
        viewModelScope.launch {
            registerDevice(appVersion)
        }
    }

    /**
     * Manual "Reconnect" action: tears down any existing session, then opens
     * a fresh one via [RegisterDevice] -- reusing the same entry point
     * [connect] uses for the initial connection.
     */
    fun reconnect() {
        viewModelScope.launch {
            connectionRepository.disconnect()
            registerDevice(appVersion())
        }
    }

    /** Switches the connection mode and persists it. */
    fun setConnectionMode(mode: ConnectionMode) {
        viewModelScope.launch {
            connectionProfileStore.updateMode(mode)
        }
    }

    /** Saves a local-network endpoint and reconnects through the Wi-Fi transport. */
    fun saveWifiEndpoint(host: String, port: Int) {
        val normalizedHost = host.trim()
        if (normalizedHost.isBlank() || port !in 1..65535) return
        viewModelScope.launch {
            connectionProfileStore.updateHost(normalizedHost)
            connectionProfileStore.updatePort(port)
            connectionProfileStore.updateMode(ConnectionMode.WIFI)
            connectionRepository.disconnect()
            registerDevice(appVersion())
        }
    }

    /** Persists the laptop's Bluetooth MAC address and switches to BLUETOOTH mode. */
    fun selectBluetoothDevice(address: String) {
        viewModelScope.launch {
            connectionProfileStore.updateBluetoothAddress(address)
            connectionProfileStore.updateMode(ConnectionMode.BLUETOOTH)
        }
    }

    /**
     * Reads the system's paired-device list and updates [pairedBluetoothDevices].
     * Requires `BLUETOOTH_CONNECT` permission on API ≥ 31 (checked by the
     * caller / Compose UI before invoking this).
     */
    @SuppressLint("MissingPermission")
    fun refreshPairedDevices() {
        if (
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.S &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.BLUETOOTH_CONNECT) !=
            PackageManager.PERMISSION_GRANTED
        ) {
            _pairedBluetoothDevices.value = emptyList()
            return
        }
        val adapter = bluetoothAdapter() ?: return
        if (!adapter.isEnabled) {
            _pairedBluetoothDevices.value = emptyList()
            return
        }
        val devices = adapter.bondedDevices
            ?.map { BluetoothDeviceInfo(name = it.name ?: it.address, address = it.address) }
            ?.sortedBy { it.name }
            ?: emptyList()
        _pairedBluetoothDevices.value = devices
    }

    private fun appVersion(): String = try {
        @Suppress("DEPRECATION")
        context.packageManager.getPackageInfo(context.packageName, 0).versionName ?: "unknown"
    } catch (e: Exception) {
        "unknown"
    }

    private fun bluetoothAdapter(): BluetoothAdapter? =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            (context.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager)?.adapter
        } else {
            @Suppress("DEPRECATION")
            BluetoothAdapter.getDefaultAdapter()
        }
}
