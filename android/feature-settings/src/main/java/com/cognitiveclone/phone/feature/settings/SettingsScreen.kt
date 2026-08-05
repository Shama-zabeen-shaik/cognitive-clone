package com.cognitiveclone.phone.feature.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.cognitiveclone.phone.core.model.domain.ConnectionMode

/**
 * Module 14 -- user-facing settings / privacy-controls screen.
 *
 * [onStartSensingRequested]/[onStopSensingRequested] are invoked alongside
 * the persisted toggle in [SettingsViewModel.setSensingEnabled]; a human
 * wires these to
 * `com.cognitiveclone.phone.service.SensingForegroundService.start(context)`/
 * `.stop(context)` from `app/`'s nav host, since a feature module cannot
 * reference `app/` (wrong dependency direction).
 */
@Composable
fun SettingsScreen(
    viewModel: SettingsViewModel = hiltViewModel(),
    onStartSensingRequested: () -> Unit = {},
    onStopSensingRequested: () -> Unit = {},
    onOpenPermissions: () -> Unit = {},
    onOpenDiagnostics: () -> Unit = {},
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    var hostInput by remember { mutableStateOf("") }
    var portInput by remember { mutableStateOf("") }
    var portError by remember { mutableStateOf(false) }
    var formInitialized by remember { mutableStateOf(false) }
    var showDeleteAllConfirm by remember { mutableStateOf(false) }

    // Seed the editable form fields once from the loaded profile, then leave
    // them under the user's control (don't clobber in-progress edits every
    // time upstream state recomposes).
    LaunchedEffect(state.isLoading) {
        if (!formInitialized && !state.isLoading) {
            hostInput = state.connectionProfile.host
            portInput = state.connectionProfile.port.toString()
            formInitialized = true
        }
    }

    Scaffold { paddingValues ->
        LazyColumn(
            modifier = Modifier
                .padding(paddingValues)
                .fillMaxWidth()
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            item {
                Text(text = "Settings", style = MaterialTheme.typography.headlineMedium)
                Text(
                    text = "Your signals, your boundaries, your control.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                HorizontalDivider()
            }

            item {
                Text(text = "Trust & diagnostics", style = MaterialTheme.typography.titleMedium)
                Text(
                    text = "Review access, connection health and exactly what stays on this phone.",
                    style = MaterialTheme.typography.bodySmall,
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = onOpenPermissions) { Text("Permissions") }
                    OutlinedButton(onClick = onOpenDiagnostics) { Text("Diagnostics") }
                }
                HorizontalDivider()
            }

            item {
                Text(text = "Signal controls", style = MaterialTheme.typography.titleMedium)
                Text(
                    text = "Local to this screen for now -- see onboarding for the full consent flow.",
                    style = MaterialTheme.typography.bodySmall,
                )
            }
            items(SignalNames.ALL) { signalName ->
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(text = signalName, modifier = Modifier.padding(top = 12.dp))
                    Switch(
                        checked = state.signalStates[signalName] ?: true,
                        onCheckedChange = { enabled -> viewModel.setSignalEnabled(signalName, enabled) },
                    )
                }
            }

            item {
                HorizontalDivider()
                Text(text = "Sampling intervals (fixed, not yet configurable)", style = MaterialTheme.typography.titleMedium)
                Text(text = "Activity cadence: every ${SamplingIntervals.ACTIVITY_CADENCE_SECONDS}s")
                Text(text = "Score publish interval: every ${SamplingIntervals.SCORE_PUBLISH_INTERVAL_SECONDS}s")
                HorizontalDivider()
            }

            item {
                Text(text = "Connection", style = MaterialTheme.typography.titleMedium)
                OutlinedTextField(
                    value = hostInput,
                    onValueChange = { hostInput = it },
                    label = { Text("Laptop host") },
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = portInput,
                    onValueChange = { portInput = it; portError = false },
                    label = { Text("Port") },
                    isError = portError,
                    modifier = Modifier.fillMaxWidth(),
                )
                if (portError) {
                    Text(
                        text = "Enter a valid port between 1 and 65535.",
                        color = MaterialTheme.colorScheme.error,
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    ConnectionMode.entries.forEach { mode ->
                        val selected = state.connectionProfile.mode == mode
                        if (selected) {
                            Button(onClick = { viewModel.updateMode(mode) }) { Text(mode.name) }
                        } else {
                            OutlinedButton(onClick = { viewModel.updateMode(mode) }) { Text(mode.name) }
                        }
                    }
                }
                Button(
                    onClick = {
                        viewModel.updateHost(hostInput)
                        val applied = viewModel.updatePort(portInput)
                        portError = !applied
                    },
                ) {
                    Text("Save connection settings")
                }
                HorizontalDivider()
            }

            item {
                Text(text = "Privacy", style = MaterialTheme.typography.titleMedium)
                Text(
                    text = "Seventh Sense collects behavior/environment signals (see the six toggles above) " +
                        "to estimate focus, energy, and overload -- never raw notification/message content. " +
                        "Full details are in the onboarding flow's privacy explanation.",
                    style = MaterialTheme.typography.bodySmall,
                )
                HorizontalDivider()
            }

            item {
                Text(text = "Sensing", style = MaterialTheme.typography.titleMedium)
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(text = if (state.sensingEnabled) "Sensing enabled" else "Sensing stopped")
                    Switch(
                        checked = state.sensingEnabled,
                        onCheckedChange = { enabled ->
                            viewModel.setSensingEnabled(enabled)
                            if (enabled) onStartSensingRequested() else onStopSensingRequested()
                        },
                    )
                }
                HorizontalDivider()
            }

            item {
                Text(text = "Data management", style = MaterialTheme.typography.titleMedium)
                Button(onClick = { showDeleteAllConfirm = true }) {
                    Text("Delete all local data")
                }
            }
        }
    }

    if (showDeleteAllConfirm) {
        AlertDialog(
            onDismissRequest = { showDeleteAllConfirm = false },
            title = { Text("Delete all local data?") },
            text = {
                Text(
                    "This permanently deletes the queued event log, check-in history, and intervention " +
                        "history stored on this device. This cannot be undone.",
                )
            },
            confirmButton = {
                Button(onClick = {
                    viewModel.deleteAllLocalData()
                    showDeleteAllConfirm = false
                }) { Text("Delete all local data") }
            },
            dismissButton = {
                OutlinedButton(onClick = { showDeleteAllConfirm = false }) { Text("Cancel") }
            },
        )
    }
}
