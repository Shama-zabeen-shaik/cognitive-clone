package com.cognitiveclone.phone.feature.context

import androidx.compose.foundation.BorderStroke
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
            Text(
                text = "YOUR PRIVATE CONSTELLATION",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.secondary,
            )
            Text(text = "Your day, understood quietly.", style = MaterialTheme.typography.headlineLarge)
            Text(
                text = "A live view of the signals your phone derives locally—never your private content.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary,
                ),
            ) {
                Column(
                    modifier = Modifier.padding(horizontal = 22.dp, vertical = 24.dp),
                    verticalArrangement = Arrangement.spacedBy(18.dp),
                ) {
                    DataSourceBadge(state.dataSourceLabel)
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(
                            text = "PRESENT MOMENT",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onPrimary.copy(alpha = 0.62f),
                        )
                        Text(
                            text = state.connectionStatus.displayName(),
                            style = MaterialTheme.typography.headlineMedium,
                        )
                        Text(
                            text = "Your phone is contributing context to Seventh Sense.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onPrimary.copy(alpha = 0.72f),
                        )
                    }
                }
            }

            Text(text = "Right now", style = MaterialTheme.typography.titleLarge)
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                MetricCard(
                    label = "ACTIVITY",
                    value = state.activityType.name.lowercase().replaceFirstChar { it.uppercase() },
                    detail = "${state.activityConfidencePercent}% confidence",
                    modifier = Modifier.weight(1f),
                )
                MetricCard(
                    label = "PLACE",
                    value = LiveContextFormatting.placeDisplayLabel(state.placeType, state.placeLabel),
                    detail = "Semantic only",
                    modifier = Modifier.weight(1f),
                )
            }

            SectionCard(title = "Attention rhythm") {
                LabeledRow("Interaction rate", "%.1f/min".format(state.interactionRatePerMinute))
                LabeledRow("Notification load", state.notificationLoadLevel.name.lowercase().replaceFirstChar { it.uppercase() })
                LabeledRow("Notification burst score", LiveContextFormatting.formatScore(state.notificationBurstScore))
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
            text = "LIVE · $label",
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSecondaryContainer,
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
        )
    }
}

@Composable
private fun MetricCard(
    label: String,
    value: String,
    detail: String,
    modifier: Modifier = Modifier,
) {
    Card(
        modifier = modifier,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.secondary)
            Text(value, style = MaterialTheme.typography.titleLarge)
            Text(detail, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun SectionCard(title: String, content: @Composable ColumnScope.() -> Unit) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
    ) {
        Column(modifier = Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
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
        Text(text = label, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(text = value, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface)
    }
}
