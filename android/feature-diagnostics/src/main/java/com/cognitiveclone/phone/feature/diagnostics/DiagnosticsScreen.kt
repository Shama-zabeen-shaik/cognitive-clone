package com.cognitiveclone.phone.feature.diagnostics

import android.content.Intent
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
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.cognitiveclone.phone.core.database.QueuedEventEntity

/**
 * Module 14 -- development-only diagnostics screen. Not part of the normal
 * user-facing flow; a human wires this into a debug-only nav destination.
 */
@Composable
fun DiagnosticsScreen(viewModel: DiagnosticsViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current

    var showClearQueueConfirm by remember { mutableStateOf(false) }

    Scaffold { paddingValues ->
        LazyColumn(
            modifier = Modifier
                .padding(paddingValues)
                .fillMaxWidth()
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            item {
                Text(text = "Diagnostics", style = MaterialTheme.typography.headlineMedium)
                Text(text = "Data source: ${state.dataSourceLabel}", style = MaterialTheme.typography.labelLarge)
                HorizontalDivider()
            }

            item {
                Text(text = "Connection", style = MaterialTheme.typography.titleMedium)
                Text(text = "Status: ${state.connectionStatus}")
                Text(text = "Device ID: ${state.deviceId ?: "<unknown>"}")
                Text(text = "Last error: ${state.lastError ?: "<none>"}")
                Text(text = "Last sync (epoch ms): ${state.lastSyncAtEpochMs ?: "<never>"}")
                Text(text = "Last acknowledged event timestamp: ${state.lastAcknowledgedEventAtRaw ?: "<none>"}")
                HorizontalDivider()
            }

            item {
                Text(text = "Event queue", style = MaterialTheme.typography.titleMedium)
                Text(text = "Active: ${state.activeQueueSize} / ${state.maxQueueSize}")
                Text(text = "Total (incl. acked/dead-letter): ${state.totalQueueSize}")
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = { viewModel.refresh() }) { Text("Refresh") }
                    Button(onClick = { showClearQueueConfirm = true }) { Text("Clear queue") }
                }
                HorizontalDivider()
            }

            item {
                Text(text = "Permissions / capabilities", style = MaterialTheme.typography.titleMedium)
                if (state.capabilities.isEmpty()) {
                    Text(text = "<none reported>")
                } else {
                    state.capabilities.entries.sortedBy { it.key }.forEach { (name, capabilityState) ->
                        Text(text = "$name: $capabilityState")
                    }
                }
                HorizontalDivider()
            }

            item {
                Text(text = "Recent semantic events (${state.recentEvents.size})", style = MaterialTheme.typography.titleMedium)
            }
            items(state.recentEvents.take(MAX_RENDERED_EVENTS)) { event ->
                RecentEventRow(event)
            }
            if (state.recentEvents.isEmpty()) {
                item { Text(text = "<none queued>") }
            }

            item {
                HorizontalDivider()
                Text(
                    text = "Recent check-ins: ${state.recentCheckIns.size}  |  Recent interventions: ${state.recentInterventions.size}",
                    style = MaterialTheme.typography.bodyMedium,
                )
                HorizontalDivider()
            }

            item {
                Button(
                    onClick = {
                        val exportText = buildDiagnosticsExportText(state.toExportInput(), System.currentTimeMillis())
                        val sendIntent = Intent(Intent.ACTION_SEND).apply {
                            type = "text/plain"
                            putExtra(Intent.EXTRA_TEXT, exportText)
                        }
                        context.startActivity(Intent.createChooser(sendIntent, "Export redacted diagnostics"))
                    },
                ) {
                    Text("Export redacted diagnostics")
                }
            }
        }
    }

    if (showClearQueueConfirm) {
        AlertDialog(
            onDismissRequest = { showClearQueueConfirm = false },
            title = { Text("Clear queue?") },
            text = { Text("This permanently deletes every queued event, including anything not yet sent. This cannot be undone.") },
            confirmButton = {
                Button(onClick = {
                    viewModel.clearQueue()
                    showClearQueueConfirm = false
                }) { Text("Clear queue") }
            },
            dismissButton = {
                OutlinedButton(onClick = { showClearQueueConfirm = false }) { Text("Cancel") }
            },
        )
    }
}

@Composable
private fun RecentEventRow(event: QueuedEventEntity) {
    // Deliberately shows only eventType/timestamp/status -- never payloadJson,
    // matching this project's metadata-only diagnostics convention.
    Text(text = "${event.eventType}  --  ${event.timestamp}  --  ${event.status}")
}

private const val MAX_RENDERED_EVENTS = 100
