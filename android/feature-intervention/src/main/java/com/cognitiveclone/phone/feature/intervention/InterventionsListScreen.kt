package com.cognitiveclone.phone.feature.intervention

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import java.text.DateFormat
import java.util.Date

/**
 * Interventions list screen (Module 14): recent intervention outcomes from
 * local history, most recent first. If the most recent row is an
 * actionable `START_BREATHING` command, surfaces a prominent "Start"
 * affordance -- navigation into the real breathing screen is owned by
 * whoever wires the nav host (a human, per this module's spec), hence the
 * exposed [onStartBreathing] lambda rather than this screen navigating
 * itself.
 */
@Composable
fun InterventionsListScreen(
    onStartBreathing: (commandId: String) -> Unit,
    onStartRecovery: (commandId: String) -> Unit,
    viewModel: InterventionsListViewModel = hiltViewModel(),
) {
    val items by viewModel.items.collectAsStateWithLifecycle()

    Scaffold { paddingValues ->
        if (items.isEmpty()) {
            Box(
                modifier = Modifier.padding(paddingValues).fillMaxSize(),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    text = "No interventions yet",
                    style = MaterialTheme.typography.bodyLarge,
                    textAlign = TextAlign.Center,
                )
            }
        } else {
            LazyColumn(
                modifier = Modifier.padding(paddingValues).fillMaxSize(),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                items(items, key = { it.interventionId }) { item ->
                    InterventionRow(item, onStartBreathing, onStartRecovery)
                }
            }
        }
    }
}

@Composable
private fun InterventionRow(
    item: InterventionListItemUiModel,
    onStartBreathing: (commandId: String) -> Unit,
    onStartRecovery: (commandId: String) -> Unit,
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(text = item.commandType.displayCommandType(), style = MaterialTheme.typography.titleMedium)
            Text(text = "Received: ${formatTimestamp(item.receivedAtEpochMs)}", style = MaterialTheme.typography.bodySmall)
            Text(text = "Status: ${item.statusLabel}", style = MaterialTheme.typography.bodyMedium)
            if (item.showStartBreathingAction) {
                Button(onClick = { onStartBreathing(item.interventionId) }) {
                    Text("Start breathing exercise")
                }
            }
            if (item.showStartRecoveryAction) {
                Button(onClick = { onStartRecovery(item.interventionId) }) {
                    Text("Open Nori's recovery room")
                }
            }
        }
    }
}

private fun String.displayCommandType(): String =
    lowercase().split("_").joinToString(" ") { it.replaceFirstChar(Char::uppercase) }

private fun formatTimestamp(epochMs: Long): String =
    DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT).format(Date(epochMs))
