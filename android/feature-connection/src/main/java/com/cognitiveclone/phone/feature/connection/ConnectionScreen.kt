package com.cognitiveclone.phone.feature.connection

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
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
 * mode (USB/ADB vs Wi-Fi), the configured laptop endpoint, device/session
 * identity, last heartbeat/synchronization timestamps, and a manual
 * Reconnect action -- all backed by
 * [com.cognitiveclone.phone.core.model.domain.ConnectionState] and
 * [com.cognitiveclone.phone.core.network.ConnectionProfile], both already
 * tracked live by [ConnectionRepository][com.cognitiveclone.phone.data.ConnectionRepository]
 * / [ConnectionProfileStore][com.cognitiveclone.phone.core.network.ConnectionProfileStore].
 */
@Composable
fun ConnectionScreen(viewModel: ConnectionViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val profile by viewModel.profile.collectAsStateWithLifecycle()

    Scaffold { paddingValues ->
        Column(
            modifier = Modifier
                .padding(paddingValues)
                .fillMaxSize()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
            horizontalAlignment = Alignment.Start,
        ) {
            Text(text = "Cognitive Clone", style = MaterialTheme.typography.headlineMedium)
            Text(text = "Status: ${state.status}")
            Text(text = "Mode: ${modeLabel(state.connectionMode)}")
            Text(text = "Laptop endpoint: ${profile.host}:${profile.port}")

            HorizontalDivider()

            Text(text = "Device ID: ${state.deviceId ?: "—"}")
            Text(text = "Session ID: ${state.session?.sessionId ?: "—"}")
            Text(text = "Queue size: ${state.queueSize}")

            HorizontalDivider()

            Text(text = "Last heartbeat: ${formatTimestamp(state.lastHeartbeatAtEpochMs)}")
            Text(text = "Last synchronization: ${formatTimestamp(state.lastSyncAtEpochMs)}")

            state.lastError?.let { error ->
                Text(text = "Last error: $error", color = MaterialTheme.colorScheme.error)
            }

            HorizontalDivider()

            Button(onClick = viewModel::reconnect) {
                Text("Reconnect")
            }
        }
    }
}

private fun modeLabel(mode: ConnectionMode): String = when (mode) {
    ConnectionMode.USB_ADB -> "USB / ADB"
    ConnectionMode.WIFI -> "Wi-Fi"
}

private val timestampFormatter: DateTimeFormatter =
    DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss").withZone(ZoneId.systemDefault())

private fun formatTimestamp(epochMs: Long?): String {
    if (epochMs == null) return "Never"
    return timestampFormatter.format(Instant.ofEpochMilli(epochMs))
}
