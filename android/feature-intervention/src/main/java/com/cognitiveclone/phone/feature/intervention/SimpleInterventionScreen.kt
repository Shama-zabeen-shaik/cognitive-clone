package com.cognitiveclone.phone.feature.intervention

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle

/**
 * Placeholder intervention screens for `START_FOCUS_MODE` and
 * `START_RECOVERY_MODE` -- the spec calls for a simple description +
 * Cancel/Complete screen here, not the full guided-exercise treatment
 * [BreathingScreen] gets. Deliberately described as "a Cognitive Clone
 * application mode", never as disabling/changing anything at the OS level
 * (this project's explicit constraint -- no on-device claim exceeds what's
 * actually implemented).
 */
@Composable
fun FocusModeScreen(
    commandId: String,
    onDone: () -> Unit = {},
    viewModel: SimpleInterventionViewModel = hiltViewModel(),
) {
    SimpleInterventionContent(
        commandId = commandId,
        title = "Focus Mode",
        description = "Cognitive Clone is applying its Focus Mode application setting. This changes behavior " +
            "within the Cognitive Clone app only -- it is not an Android system feature and does not disable " +
            "notifications, apps, or any OS-level function.",
        onDone = onDone,
        viewModel = viewModel,
    )
}

@Composable
fun RecoveryModeScreen(
    commandId: String,
    onDone: () -> Unit = {},
    viewModel: SimpleInterventionViewModel = hiltViewModel(),
) {
    SimpleInterventionContent(
        commandId = commandId,
        title = "Recovery Mode",
        description = "Cognitive Clone is applying its Recovery Mode application setting, suggested after a " +
            "period of high cognitive load. This changes behavior within the Cognitive Clone app only -- it is " +
            "not an Android system feature.",
        onDone = onDone,
        viewModel = viewModel,
    )
}

@Composable
private fun SimpleInterventionContent(
    commandId: String,
    title: String,
    description: String,
    onDone: () -> Unit,
    viewModel: SimpleInterventionViewModel,
) {
    LaunchedEffect(commandId) { viewModel.start(commandId) }

    val state by viewModel.uiState.collectAsStateWithLifecycle()
    LaunchedEffect(state.isDone) { if (state.isDone) onDone() }

    Scaffold { paddingValues ->
        Column(
            modifier = Modifier
                .padding(paddingValues)
                .fillMaxSize()
                .padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            Text(text = title, style = MaterialTheme.typography.headlineMedium)
            Spacer(Modifier.height(12.dp))
            Text(text = description, style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(32.dp))
            Row {
                OutlinedButton(onClick = { viewModel.cancel() }) { Text("Cancel") }
                Spacer(Modifier.width(16.dp))
                Button(onClick = { viewModel.complete() }) { Text("Complete") }
            }
        }
    }
}
