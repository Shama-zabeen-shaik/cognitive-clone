package com.cognitiveclone.phone.feature.connection

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.cognitiveclone.phone.core.model.domain.ConnectionMode
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/**
 * Connection screen (Module 14 "Connection"): connection status, transport
 * mode selector (USB/ADB · Wi-Fi · Bluetooth), the configured laptop
 * endpoint, device/session identity, last heartbeat/synchronization
 * timestamps, and a manual Reconnect action.
 *
 * When Bluetooth mode is selected the screen shows the phone's paired-device
 * list so the user can tap the laptop to set its MAC address as the target.
 */
@Composable
fun ConnectionScreen(viewModel: ConnectionViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val profile by viewModel.profile.collectAsStateWithLifecycle()
    val pairedDevices by viewModel.pairedBluetoothDevices.collectAsStateWithLifecycle()
    var wifiHost by remember(profile.host) { mutableStateOf(profile.host) }
    var wifiPort by remember(profile.port) { mutableStateOf(profile.port.toString()) }

    // Bluetooth device enumeration requires BLUETOOTH_CONNECT on modern
    // Android. Do not touch that API for the default USB/Wi-Fi modes.
    LaunchedEffect(profile.mode) {
        if (profile.mode == ConnectionMode.BLUETOOTH) {
            viewModel.refreshPairedDevices()
        }
    }

    Scaffold { paddingValues ->
        LazyColumn(
            modifier = Modifier
                .padding(paddingValues)
                .fillMaxSize()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            item {
                Text(text = "Your devices", style = MaterialTheme.typography.headlineMedium)
                Text(
                    text = "Private connections, coordinated quietly.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Text(text = "Status: ${state.status}")
                Text(text = "Mode: ${modeLabel(state.connectionMode)}")
            }

            // ---- Transport mode selector ------------------------------------
            item {
                HorizontalDivider()
                Spacer(Modifier.height(4.dp))
                Text(text = "Transport", style = MaterialTheme.typography.titleSmall)
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    modifier = Modifier.padding(top = 4.dp),
                ) {
                    ConnectionMode.entries.forEach { mode ->
                        FilterChip(
                            selected = profile.mode == mode,
                            onClick = {
                                viewModel.setConnectionMode(mode)
                                if (mode == ConnectionMode.BLUETOOTH) {
                                    viewModel.refreshPairedDevices()
                                }
                            },
                            label = { Text(modeLabel(mode)) },
                        )
                    }
                }
            }

            // ---- Mode-specific endpoint info --------------------------------
            item {
                when (profile.mode) {
                    ConnectionMode.BLUETOOTH -> {
                        val btAddress = profile.bluetoothAddress
                        if (btAddress != null) {
                            Text(text = "Laptop BT address: $btAddress")
                        } else {
                            Text(
                                text = "No laptop selected — tap a paired device below.",
                                color = MaterialTheme.colorScheme.error,
                            )
                        }
                    }
                    else -> {
                        Text(text = "Laptop endpoint: ${profile.host}:${profile.port}")
                    }
                }
            }

            if (profile.mode == ConnectionMode.WIFI) {
                item {
                    Text(
                        text = "Use the laptop's Wi-Fi IP, not 127.0.0.1. Both devices must be on the same trusted network.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Spacer(Modifier.height(8.dp))
                    OutlinedTextField(
                        value = wifiHost,
                        onValueChange = { wifiHost = it },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("Laptop Wi-Fi IP") },
                        singleLine = true,
                    )
                    Spacer(Modifier.height(8.dp))
                    OutlinedTextField(
                        value = wifiPort,
                        onValueChange = { wifiPort = it.filter(Char::isDigit) },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("Port") },
                        singleLine = true,
                    )
                    Spacer(Modifier.height(8.dp))
                    Button(onClick = { viewModel.saveWifiEndpoint(wifiHost, wifiPort.toIntOrNull() ?: 8420) }) {
                        Text("Use Wi-Fi connection")
                    }
                }
            }

            // ---- Bluetooth paired-device picker (only in BT mode) -----------
            if (profile.mode == ConnectionMode.BLUETOOTH) {
                item {
                    HorizontalDivider()
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = "Paired devices",
                            style = MaterialTheme.typography.titleSmall,
                        )
                        OutlinedButton(onClick = viewModel::refreshPairedDevices) {
                            Text("Refresh")
                        }
                    }
                }

                if (pairedDevices.isEmpty()) {
                    item {
                        Text(
                            text = "No paired devices found. Pair your laptop via Bluetooth settings first.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                } else {
                    items(pairedDevices, key = { it.address }) { device ->
                        val isSelected = profile.bluetoothAddress == device.address
                        Card(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable { viewModel.selectBluetoothDevice(device.address) },
                            colors = CardDefaults.cardColors(
                                containerColor = if (isSelected)
                                    MaterialTheme.colorScheme.primaryContainer
                                else
                                    MaterialTheme.colorScheme.surfaceVariant,
                            ),
                        ) {
                            Column(modifier = Modifier.padding(12.dp)) {
                                Text(
                                    text = device.name,
                                    style = MaterialTheme.typography.bodyMedium,
                                )
                                Text(
                                    text = device.address,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                                if (isSelected) {
                                    Text(
                                        text = "✓ Selected as laptop",
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.primary,
                                    )
                                }
                            }
                        }
                    }
                }
            }

            // ---- Session / identity info ------------------------------------
            item {
                HorizontalDivider()
                Text(text = "Device ID: ${state.deviceId ?: "—"}")
                Text(text = "Session ID: ${state.session?.sessionId ?: "—"}")
                Text(text = "Queue size: ${state.queueSize}")
            }

            item {
                HorizontalDivider()
                Text(text = "Last heartbeat: ${formatTimestamp(state.lastHeartbeatAtEpochMs)}")
                Text(text = "Last synchronization: ${formatTimestamp(state.lastSyncAtEpochMs)}")
            }

            state.lastError?.let { error ->
                item {
                    Text(text = "Last error: $error", color = MaterialTheme.colorScheme.error)
                }
            }

            item {
                HorizontalDivider()
                Button(onClick = viewModel::reconnect) {
                    Text("Reconnect")
                }
            }
        }
    }
}

private fun modeLabel(mode: ConnectionMode?): String = when (mode) {
    ConnectionMode.USB_ADB -> "USB / ADB"
    ConnectionMode.WIFI -> "Wi-Fi"
    ConnectionMode.BLUETOOTH -> "Bluetooth"
    null -> "—"
}

private val timestampFormatter: DateTimeFormatter =
    DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss").withZone(ZoneId.systemDefault())

private fun formatTimestamp(epochMs: Long?): String {
    if (epochMs == null) return "Never"
    return timestampFormatter.format(Instant.ofEpochMilli(epochMs))
}
