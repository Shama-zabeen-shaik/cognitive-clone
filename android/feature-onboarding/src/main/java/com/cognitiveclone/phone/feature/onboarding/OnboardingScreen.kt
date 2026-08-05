package com.cognitiveclone.phone.feature.onboarding

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle

/**
 * Onboarding/consent screen (Module 14 "Onboarding"): explains what
 * Cognitive Clone is, what this phone contributes, what is never collected,
 * and lets the user set per-signal consent toggles before continuing.
 *
 * Navigation is not owned by this module — [onOnboardingComplete] is invoked
 * once [RegisterDevice][com.cognitiveclone.phone.domain.RegisterDevice]
 * succeeds, and the caller wires it into the real nav host.
 */
@Composable
fun OnboardingScreen(
    onOnboardingComplete: () -> Unit,
    viewModel: OnboardingViewModel = hiltViewModel(),
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    Scaffold { paddingValues ->
        LazyColumn(
            modifier = Modifier
                .padding(paddingValues)
                .fillMaxWidth()
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item {
                Text(
                    text = "Welcome to Cognitive Clone",
                    style = MaterialTheme.typography.headlineMedium,
                    modifier = Modifier.padding(top = 16.dp),
                )
            }
            item {
                Text(
                    text = "Cognitive Clone is a distributed, privacy-first system that builds a " +
                        "personalized cognitive-state model across your Snapdragon devices. This " +
                        "phone contributes signals derived from your day-to-day device usage — " +
                        "never raw content.",
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
            item {
                Text(
                    text = "What this phone contributes (as derived scores only)",
                    style = MaterialTheme.typography.titleMedium,
                )
            }
            item {
                Text(
                    text = "• Activity and mobility state\n" +
                        "• Screen and interaction rhythm\n" +
                        "• App-usage and notification-load summaries\n" +
                        "• Device context (battery, connectivity)\n" +
                        "• Optional semantic location",
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
            item {
                Text(
                    text = "What is never collected",
                    style = MaterialTheme.typography.titleMedium,
                )
            }
            item {
                Text(
                    text = "• Screen contents or typed text\n" +
                        "• Passwords\n" +
                        "• Message or email content\n" +
                        "• Clipboard content\n" +
                        "• Notification title, body, or sender\n" +
                        "• Raw GPS coordinates (by default)\n" +
                        "• Camera or microphone (this app uses neither)",
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
            item { HorizontalDivider() }
            item {
                Text(
                    text = "Choose what to share",
                    style = MaterialTheme.typography.titleMedium,
                )
            }
            items(ConsentSignals.ALL) { signal ->
                ConsentToggleRow(
                    signalName = signal,
                    enabled = uiState.consent[signal] ?: ConsentSignals.defaultFor(signal),
                    onToggle = { viewModel.setConsent(signal, it) },
                )
            }
            item { HorizontalDivider() }
            uiState.errorMessage?.let { error ->
                item {
                    Text(
                        text = "Couldn't complete registration: $error",
                        color = MaterialTheme.colorScheme.error,
                        style = MaterialTheme.typography.bodyMedium,
                    )
                }
            }
            item {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(vertical = 16.dp),
                    horizontalArrangement = Arrangement.Center,
                ) {
                    if (uiState.isSubmitting) {
                        CircularProgressIndicator()
                    } else {
                        Button(onClick = { viewModel.completeOnboarding(onOnboardingComplete) }) {
                            Text("Continue")
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ConsentToggleRow(
    signalName: String,
    enabled: Boolean,
    onToggle: (Boolean) -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(modifier = Modifier.padding(end = 8.dp)) {
            Text(text = ConsentSignals.labelFor(signalName), style = MaterialTheme.typography.bodyLarge)
            Text(
                text = ConsentSignals.descriptionFor(signalName),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Switch(checked = enabled, onCheckedChange = onToggle)
    }
}
