package com.cognitiveclone.phone.feature.context

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.cognitiveclone.phone.core.model.domain.ConnectionStatus

/**
 * Live Context screen (Module 14): a dashboard of everything the phone
 * currently observes about the user, all live-updating from
 * [LiveContextViewModel]'s combined sensing flows. Matches
 * `feature-connection`'s `ConnectionScreen` Compose style (Scaffold,
 * state-driven composables, `hiltViewModel()`,
 * `collectAsStateWithLifecycle()`).
 */
@Composable
fun LiveContextScreen(viewModel: LiveContextViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    LiveContextContent(state)
}

@Composable
private fun LiveContextContent(state: LiveContextUiState) {
    Scaffold { paddingValues ->
        Column(
            modifier = Modifier
                .padding(paddingValues)
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(text = "Live Context", style = MaterialTheme.typography.headlineMedium)
            DataSourceBadge(state.dataSourceLabel)

            SectionCard(title = "Session") {
                LabeledRow("Connection", state.connectionStatus.displayName())
            }

            SectionCard(title = "Activity") {
                LabeledRow("Type", state.activityType.name.lowercase().replaceFirstChar { it.uppercase() })
                LabeledRow("Confidence", "${state.activityConfidencePercent}%")
            }

            SectionCard(title = "Place") {
                LabeledRow("Semantic place", LiveContextFormatting.placeDisplayLabel(state.placeType, state.placeLabel))
            }

            SectionCard(title = "Interaction & notifications") {
                LabeledRow("Interaction rate", "%.1f/min".format(state.interactionRatePerMinute))
                LabeledRow("Notification load", state.notificationLoadLevel.name.lowercase().replaceFirstChar { it.uppercase() })
                LabeledRow("Notification burst score", LiveContextFormatting.formatScore(state.notificationBurstScore))
            }

            SectionCard(title = "Cognitive-feature scores (5 min)") {
                LabeledRow("App switching", LiveContextFormatting.formatScore(state.appSwitchingScore))
                LabeledRow("Phone engagement", LiveContextFormatting.formatScore(state.phoneEngagementScore))
            }

            SectionCard(title = "Device") {
                LabeledRow("Battery", LiveContextFormatting.formatBatteryPercent(state.batteryPercent))
                LabeledRow("Charging", if (state.isCharging) "Yes" else "No")
                LabeledRow("Network", state.networkType.name.lowercase().replaceFirstChar { it.uppercase() })
            }
        }
    }
}

private fun ConnectionStatus.displayName(): String = when (this) {
    ConnectionStatus.DISCONNECTED -> "Disconnected"
    ConnectionStatus.CONNECTING -> "Connecting"
    ConnectionStatus.REGISTERING -> "Registering"
    ConnectionStatus.CONNECTED -> "Connected"
    ConnectionStatus.RECONNECTING -> "Reconnecting"
    ConnectionStatus.REJECTED -> "Rejected"
}

@Composable
private fun DataSourceBadge(label: String) {
    Surface(
        color = MaterialTheme.colorScheme.secondaryContainer,
        shape = MaterialTheme.shapes.small,
    ) {
        Text(
            text = "Data source: $label",
            style = MaterialTheme.typography.labelMedium,
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
        )
    }
}

@Composable
private fun SectionCard(title: String, content: @Composable ColumnScope.() -> Unit) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(text = title, style = MaterialTheme.typography.titleMedium)
            content()
        }
    }
}

@Composable
private fun LabeledRow(label: String, value: String) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Text(text = label, style = MaterialTheme.typography.bodyMedium)
        Text(text = value, style = MaterialTheme.typography.bodyMedium)
    }
}
