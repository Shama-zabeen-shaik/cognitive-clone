package com.cognitiveclone.phone.feature.connection

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle

/**
 * Stub screen (see module-level docs: full Compose UI for connection setup,
 * pairing, and diagnostics is a later pass). This pass just proves the
 * `app` -> `feature-connection` -> `domain`/`data` wiring compiles and
 * renders live [com.cognitiveclone.phone.core.model.domain.ConnectionState].
 */
@Composable
fun ConnectionScreen(viewModel: ConnectionViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    Scaffold { paddingValues ->
        Column(
            modifier = Modifier
                .padding(paddingValues)
                .fillMaxSize(),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(text = "Cognitive Clone", style = MaterialTheme.typography.headlineMedium)
            Text(text = "Status: ${state.status}")
            state.deviceId?.let { Text(text = "Device: $it") }
            Text(text = "Queue size: ${state.queueSize}")
        }
    }
}
