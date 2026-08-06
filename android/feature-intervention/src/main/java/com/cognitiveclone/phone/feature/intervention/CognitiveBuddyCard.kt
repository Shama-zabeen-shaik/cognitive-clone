package com.cognitiveclone.phone.feature.intervention

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun CognitiveBuddyCard(presentation: CognitiveBuddyPresentation) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer),
    ) {
        Row(
            modifier = Modifier.padding(16.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text("●", style = MaterialTheme.typography.headlineMedium, color = MaterialTheme.colorScheme.primary)
            Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
                Text(buddyModeLabel(presentation.mode), style = MaterialTheme.typography.labelLarge)
                Text(presentation.message, style = MaterialTheme.typography.bodyMedium)
                Text(
                    if (presentation.audioEnabled) "Local audio available" else "Silent support",
                    style = MaterialTheme.typography.labelSmall,
                )
            }
        }
    }
}

private fun buddyModeLabel(mode: BuddyMode): String = when (mode) {
    BuddyMode.SUPPORT_AVAILABLE -> "Support available"
    BuddyMode.GUIDED_BREATHING_READY -> "Guided breathing ready"
    BuddyMode.BREATHING_TOGETHER -> "Breathing together"
    BuddyMode.QUIET_SUPPORT_ACTIVE -> "Quiet support active"
    BuddyMode.AMBIENT_SUPPORT_ACTIVE -> "Ambient support active"
    BuddyMode.RECOVERY_COMPLETE -> "Recovery complete"
    BuddyMode.MEETING_SAFE -> "Meeting-safe mode"
}
