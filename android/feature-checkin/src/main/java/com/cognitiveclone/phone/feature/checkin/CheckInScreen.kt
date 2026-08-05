package com.cognitiveclone.phone.feature.checkin

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.cognitiveclone.phone.core.model.domain.EnergyLevel
import com.cognitiveclone.phone.core.model.domain.FocusLevel
import com.cognitiveclone.phone.core.model.domain.OverloadLevel

/**
 * Check-in screen (Module 8): three single-select groups (Focus / Energy /
 * Overload) and a Submit button enabled only once all three are chosen.
 * Shows a Snackbar on success (and resets selections) or an inline error on
 * failure.
 */
@Composable
fun CheckInScreen(viewModel: CheckInViewModel = hiltViewModel()) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val snackbarHostState = remember { SnackbarHostState() }

    LaunchedEffect(uiState.submittedMessage) {
        uiState.submittedMessage?.let { message ->
            snackbarHostState.showSnackbar(message)
            viewModel.dismissMessages()
        }
    }

    Scaffold(snackbarHost = { SnackbarHost(snackbarHostState) }) { paddingValues ->
        Column(
            modifier = Modifier
                .padding(paddingValues)
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text(text = "How are you doing?", style = MaterialTheme.typography.headlineMedium)

            SelectGroup(
                title = "Focus",
                options = FocusLevel.entries,
                selected = uiState.focus,
                labelFor = { it.name.lowercase().replaceFirstChar(Char::uppercase) },
                onSelect = viewModel::selectFocus,
            )
            SelectGroup(
                title = "Energy",
                options = EnergyLevel.entries,
                selected = uiState.energy,
                labelFor = { it.name.lowercase().replaceFirstChar(Char::uppercase) },
                onSelect = viewModel::selectEnergy,
            )
            SelectGroup(
                title = "Overload",
                options = OverloadLevel.entries,
                selected = uiState.overload,
                labelFor = { it.name.lowercase().replaceFirstChar(Char::uppercase) },
                onSelect = viewModel::selectOverload,
            )

            uiState.errorMessage?.let { error ->
                Text(text = "Couldn't submit: $error", color = MaterialTheme.colorScheme.error)
            }

            Button(onClick = viewModel::submit, enabled = uiState.canSubmit) {
                Text(if (uiState.isSubmitting) "Submitting…" else "Submit")
            }
        }
    }
}

@Composable
private fun <T> SelectGroup(
    title: String,
    options: List<T>,
    selected: T?,
    labelFor: (T) -> String,
    onSelect: (T) -> Unit,
) {
    Column {
        Text(text = title, style = MaterialTheme.typography.titleMedium)
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 4.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            options.forEach { option ->
                val isSelected = option == selected
                if (isSelected) {
                    Button(onClick = { onSelect(option) }) { Text(labelFor(option)) }
                } else {
                    OutlinedButton(onClick = { onSelect(option) }) { Text(labelFor(option)) }
                }
            }
        }
    }
}
