package com.cognitiveclone.phone.feature.intervention

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle

/**
 * Guided breathing screen (Module 9) -- the most detailed UI in this
 * module's spec. Shows the current phase, an animating circle (grows on
 * inhale, holds on hold, shrinks on exhale) driven by
 * [BreathingCycleState.Snapshot.phaseFraction], a per-phase countdown, and
 * a Cancel action. Auto-finishes with a completion state after
 * [BreathingCycleState.DEFAULT_CYCLES_TO_COMPLETE] cycles.
 *
 * [onDone] is not part of the spec's minimum surface but is exposed (default
 * no-op) so a human wiring the real nav host can pop this screen once the
 * exercise is cancelled or completion is acknowledged -- consistent with
 * this module's other screens exposing plain lambdas rather than owning
 * navigation themselves.
 */
@Composable
fun BreathingScreen(
    commandId: String,
    onDone: () -> Unit = {},
    viewModel: BreathingViewModel = hiltViewModel(),
) {
    LaunchedEffect(commandId) { viewModel.start(commandId) }

    val state by viewModel.uiState.collectAsStateWithLifecycle()
    LaunchedEffect(state.isCancelled) { if (state.isCancelled) onDone() }

    val snapshot = state.snapshot
    val context = LocalContext.current
    val hapticPlayer = remember(context) { BreathingHapticPlayer(context) }
    var hapticsEnabled by rememberSaveable { mutableStateOf(true) }

    // completedCycles is part of the key so INHALE is cued again at the
    // beginning of every cycle, while ordinary 50 ms timer ticks do not
    // retrigger vibration.
    LaunchedEffect(snapshot?.phase, snapshot?.completedCycles, snapshot?.isFinished) {
        if (snapshot != null && hapticsEnabled) {
            hapticPlayer.play(hapticCueFor(snapshot))
        }
    }

    Scaffold { paddingValues ->
        Column(
            modifier = Modifier
                .padding(paddingValues)
                .fillMaxSize()
                .padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            when {
                snapshot == null -> Text("Preparing...", style = MaterialTheme.typography.bodyLarge)
                snapshot.isFinished -> CompletionContent(onDone)
                else -> {
                    CognitiveBuddyCard(
                        buddyPresentation(
                            mode = BuddyMode.BREATHING_TOGETHER,
                            preferences = CognitiveBuddyPreferences(audioAllowed = false, meetingSafeMode = true),
                        ),
                    )
                    Spacer(Modifier.height(20.dp))
                    BreathingContent(
                        snapshot = snapshot,
                        hapticsEnabled = hapticsEnabled,
                        onHapticsEnabledChange = { hapticsEnabled = it },
                    )
                    Spacer(Modifier.height(32.dp))
                    OutlinedButton(onClick = { viewModel.cancel() }) { Text("Cancel") }
                }
            }
        }
    }
}

@Composable
private fun BreathingContent(
    snapshot: BreathingCycleState.Snapshot,
    hapticsEnabled: Boolean,
    onHapticsEnabledChange: (Boolean) -> Unit,
) {
    val scale by animateFloatAsState(
        targetValue = visualScaleFor(snapshot.phase, snapshot.phaseFraction),
        animationSpec = tween(durationMillis = 250, easing = LinearEasing),
        label = "breathing-circle-scale",
    )

    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Text(
            text = if (hapticsEnabled) "Gentle haptics on" else "Haptics off",
            style = MaterialTheme.typography.bodyMedium,
        )
        Switch(checked = hapticsEnabled, onCheckedChange = onHapticsEnabledChange)
    }
    Spacer(Modifier.height(24.dp))
    Text(text = phaseMessage(snapshot.phase), style = MaterialTheme.typography.titleLarge)
    Spacer(Modifier.height(6.dp))
    Text(text = phaseLabel(snapshot.phase), style = MaterialTheme.typography.labelLarge)
    Spacer(Modifier.height(24.dp))
    Box(
        modifier = Modifier
            .size(220.dp)
            .scale(scale)
            .clip(CircleShape)
            .background(MaterialTheme.colorScheme.primaryContainer),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = "${(snapshot.phaseRemainingMs / 1000L) + 1}",
            style = MaterialTheme.typography.displayMedium,
            color = MaterialTheme.colorScheme.onPrimaryContainer,
        )
    }
    Spacer(Modifier.height(16.dp))
    Text(
        text = "Cycle ${(snapshot.completedCycles + 1).coerceAtMost(BreathingCycleState.DEFAULT_CYCLES_TO_COMPLETE)} of ${BreathingCycleState.DEFAULT_CYCLES_TO_COMPLETE}",
        style = MaterialTheme.typography.bodyMedium,
    )
}

@Composable
private fun CompletionContent(onDone: () -> Unit) {
    Text(text = "✓", style = MaterialTheme.typography.displayLarge, color = MaterialTheme.colorScheme.primary)
    Spacer(Modifier.height(16.dp))
    Text(text = "One reset completed.", style = MaterialTheme.typography.headlineMedium)
    Spacer(Modifier.height(8.dp))
    Text(text = "Good reset. I'll stay quiet unless you need me.", style = MaterialTheme.typography.bodyMedium)
    Spacer(Modifier.height(24.dp))
    Button(onClick = onDone) { Text("Done") }
}

private fun phaseLabel(phase: BreathingCycleState.Phase): String = when (phase) {
    BreathingCycleState.Phase.INHALE -> "Inhale"
    BreathingCycleState.Phase.HOLD -> "Hold"
    BreathingCycleState.Phase.EXHALE -> "Exhale"
}

private fun phaseMessage(phase: BreathingCycleState.Phase): String = when (phase) {
    BreathingCycleState.Phase.INHALE -> "I'm with you. Slowly breathe in."
    BreathingCycleState.Phase.HOLD -> "Stay with the breath for a moment."
    BreathingCycleState.Phase.EXHALE -> "Let it out slowly."
}

/** Maps phase + within-phase progress to a circle scale factor: grows 0.6->1.0 on inhale, holds at 1.0, shrinks 1.0->0.6 on exhale. */
private fun visualScaleFor(phase: BreathingCycleState.Phase, fraction: Float): Float {
    val minScale = 0.6f
    val maxScale = 1.0f
    return when (phase) {
        BreathingCycleState.Phase.INHALE -> minScale + (maxScale - minScale) * fraction
        BreathingCycleState.Phase.HOLD -> maxScale
        BreathingCycleState.Phase.EXHALE -> maxScale - (maxScale - minScale) * fraction
    }
}
