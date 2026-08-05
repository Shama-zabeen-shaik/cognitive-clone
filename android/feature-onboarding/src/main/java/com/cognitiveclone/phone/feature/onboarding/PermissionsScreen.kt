package com.cognitiveclone.phone.feature.onboarding

import android.Manifest
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState

/**
 * Permissions screen (Module 14 "Permissions"): one row per capability in
 * [CapabilityNames.ALL] showing its current [CapabilityState] and a button
 * that performs the real Android action to fix it. Also re-checks
 * automatically whenever this screen resumes (e.g. returning from a system
 * Settings page), since a plain remember-once check would miss that.
 */
@Composable
fun PermissionsScreen(viewModel: PermissionsViewModel = hiltViewModel()) {
    val capabilities by viewModel.capabilities.collectAsStateWithLifecycle()

    val lifecycleOwner = LocalLifecycleOwner.current
    val currentOnResume = rememberUpdatedState(viewModel::refresh)
    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) currentOnResume.value()
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
    }

    Scaffold { paddingValues ->
        LazyColumn(
            modifier = Modifier
                .padding(paddingValues)
                .fillMaxWidth()
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            item {
                Row(
                    modifier = Modifier.fillMaxWidth().padding(vertical = 16.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(text = "Permissions", style = MaterialTheme.typography.headlineMedium)
                    OutlinedButton(onClick = viewModel::refresh) { Text("Refresh") }
                }
            }
            items(CapabilityNames.ALL, key = { it }) { capabilityName ->
                CapabilityRow(
                    capabilityName = capabilityName,
                    state = capabilities[capabilityName] ?: CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE,
                    onRefresh = viewModel::refresh,
                )
                HorizontalDivider()
            }
        }
    }
}

@Composable
private fun CapabilityRow(
    capabilityName: String,
    state: CapabilityState,
    onRefresh: () -> Unit,
) {
    val treatment = remember(state) { CapabilityPresentation.treatmentFor(state) }
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 8.dp),
    ) {
        Text(text = CapabilityPresentation.labelFor(capabilityName), style = MaterialTheme.typography.bodyLarge)
        Text(
            text = CapabilityPresentation.statusLabelFor(state),
            style = MaterialTheme.typography.bodySmall,
            color = colorFor(treatment),
        )
        Row(modifier = Modifier.padding(top = 4.dp)) {
            CapabilityActionButton(capabilityName = capabilityName, onRefresh = onRefresh)
        }
    }
}

/** The real, correct Android action for each specific capability. */
@Composable
private fun CapabilityActionButton(capabilityName: String, onRefresh: () -> Unit) {
    val context = LocalContext.current
    when (capabilityName) {
        CapabilityNames.ACTIVITY_RECOGNITION -> {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                val launcher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
                    onRefresh()
                }
                Button(onClick = { launcher.launch(Manifest.permission.ACTIVITY_RECOGNITION) }) {
                    Text("Grant")
                }
            } else {
                Text(
                    text = "Not required on this Android version",
                    style = MaterialTheme.typography.bodySmall,
                )
            }
        }

        CapabilityNames.NOTIFICATION_ACCESS -> {
            Button(onClick = { context.startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)) }) {
                Text("Open Settings")
            }
        }

        CapabilityNames.USAGE_ACCESS -> {
            Button(onClick = { context.startActivity(Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS)) }) {
                Text("Open Settings")
            }
        }

        CapabilityNames.LOCATION -> {
            val launcher = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
                onRefresh()
            }
            Button(
                onClick = {
                    launcher.launch(
                        arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION),
                    )
                },
            ) {
                Text("Grant")
            }
        }

        CapabilityNames.BATTERY_OPTIMIZATION_EXEMPT -> {
            Button(
                onClick = {
                    try {
                        context.startActivity(
                            Intent(
                                Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS,
                                Uri.parse("package:${context.packageName}"),
                            ),
                        )
                    } catch (_: ActivityNotFoundException) {
                        context.startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
                    }
                },
            ) {
                Text("Request Exemption")
            }
        }

        else -> Unit
    }
}

private fun colorFor(treatment: CapabilityPresentation.Treatment): Color = when (treatment) {
    CapabilityPresentation.Treatment.GOOD -> Color(0xFF2E7D32)
    CapabilityPresentation.Treatment.NEEDS_ACTION -> Color(0xFFC62828)
    CapabilityPresentation.Treatment.PENDING -> Color(0xFF757575)
    CapabilityPresentation.Treatment.UNSUPPORTED -> Color(0xFF9E9E9E)
    CapabilityPresentation.Treatment.FAILED -> Color(0xFFEF6C00)
    CapabilityPresentation.Treatment.TEMPORARILY_UNAVAILABLE -> Color(0xFF6A1B9A)
}
