package com.cognitiveclone.phone.feature.intervention

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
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
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle

/** Guided quiet reset whose Nori animation follows the real breathing phase. */
@Composable
fun BreathingScreen(
    commandId: String,
    onDone: () -> Unit = {},
    viewModel: BreathingViewModel = hiltViewModel(),
) {
    LaunchedEffect(commandId) { viewModel.start(commandId) }

    val state by viewModel.uiState.collectAsStateWithLifecycle()
    LaunchedEffect(state.isCancelled) { if (state.isCancelled) onDone() }

    Scaffold(containerColor = MaterialTheme.colorScheme.background) { paddingValues ->
        Column(
            modifier = Modifier
                .padding(paddingValues)
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 22.dp, vertical = 18.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            AppWordmark()
            Spacer(Modifier.height(18.dp))

            val snapshot = state.snapshot
            when {
                snapshot == null -> Text("Preparing Nori...", style = MaterialTheme.typography.bodyLarge)
                snapshot.isFinished -> CompletionContent(onDone)
                else -> BreathingContent(snapshot, onCancel = viewModel::cancel)
            }
        }
    }
}

@Composable
private fun AppWordmark() {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Box(
            modifier = Modifier
                .size(30.dp)
                .background(MaterialTheme.colorScheme.primary, RoundedCornerShape(50)),
            contentAlignment = Alignment.Center,
        ) {
            Text("N", color = Color.White, fontFamily = MaterialTheme.typography.titleLarge.fontFamily)
        }
        Column {
            Text("Seventh Sense", style = MaterialTheme.typography.titleLarge, fontSize = 19.sp)
            Text(
                "PRIVATE, MULTI-DEVICE SUPPORT",
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                fontSize = 8.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = 1.1.sp,
            )
        }
    }
}

@Composable
private fun BreathingContent(
    snapshot: BreathingCycleState.Snapshot,
    onCancel: () -> Unit,
) {
    val scale by animateFloatAsState(
        targetValue = visualScaleFor(snapshot.phase, snapshot.phaseFraction),
        animationSpec = tween(durationMillis = 180, easing = LinearEasing),
        label = "nori-breath-scale",
    )

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(MaterialTheme.colorScheme.surface, RoundedCornerShape(30.dp))
            .border(1.dp, MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(30.dp))
            .padding(horizontal = 22.dp, vertical = 24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(
            "GUIDED QUIET RESET",
            color = MaterialTheme.colorScheme.primary,
            fontWeight = FontWeight.Bold,
            fontSize = 10.sp,
            letterSpacing = 1.7.sp,
        )
        Spacer(Modifier.height(8.dp))
        Text(
            "Breathe with Nori.",
            style = MaterialTheme.typography.headlineMedium,
            textAlign = TextAlign.Center,
        )
        Text(
            "Nori's body follows the same inhale, hold, and exhale rhythm as you.",
            modifier = Modifier.padding(top = 8.dp),
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            style = MaterialTheme.typography.bodyMedium,
            textAlign = TextAlign.Center,
        )

        NoriCompanion(
            mode = NoriAnimationMode.BREATHING,
            breathScale = scale,
            modifier = Modifier.size(250.dp),
        )

        Column(
            modifier = Modifier
                .fillMaxWidth()
                .background(MaterialTheme.colorScheme.primaryContainer, RoundedCornerShape(18.dp))
                .padding(18.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(
                phaseLabel(snapshot.phase).uppercase(),
                color = MaterialTheme.colorScheme.primary,
                fontSize = 11.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = 2.sp,
            )
            Text(
                phaseCue(snapshot.phase),
                style = MaterialTheme.typography.titleLarge,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(vertical = 6.dp),
            )
            Text(
                "${(snapshot.phaseRemainingMs / 1000L) + 1}",
                style = MaterialTheme.typography.displayMedium,
                color = MaterialTheme.colorScheme.primary,
            )
        }

        Row(
            modifier = Modifier.fillMaxWidth().padding(top = 18.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(
                "Cycle ${(snapshot.completedCycles + 1).coerceAtMost(BreathingCycleState.DEFAULT_CYCLES_TO_COMPLETE)} " +
                    "of ${BreathingCycleState.DEFAULT_CYCLES_TO_COMPLETE}",
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                style = MaterialTheme.typography.bodySmall,
            )
            Text("4 · 4 · 4 rhythm", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodySmall)
        }
        OutlinedButton(onClick = onCancel, modifier = Modifier.padding(top = 16.dp)) {
            Text("End exercise")
        }
    }
}

@Composable
private fun CompletionContent(onDone: () -> Unit) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(MaterialTheme.colorScheme.surface, RoundedCornerShape(30.dp))
            .padding(28.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        NoriCompanion(
            mode = NoriAnimationMode.CALM_SINGING,
            modifier = Modifier.size(230.dp),
        )
        Text("A gentler moment.", style = MaterialTheme.typography.headlineMedium)
        Text(
            "You completed the breathing exercise. Notice how you feel before moving on.",
            modifier = Modifier.padding(vertical = 12.dp),
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
        )
        Button(
            onClick = onDone,
            colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
        ) { Text("I'm ready") }
    }
}

private fun phaseLabel(phase: BreathingCycleState.Phase): String = when (phase) {
    BreathingCycleState.Phase.INHALE -> "Inhale"
    BreathingCycleState.Phase.HOLD -> "Hold"
    BreathingCycleState.Phase.EXHALE -> "Exhale"
}

private fun phaseCue(phase: BreathingCycleState.Phase): String = when (phase) {
    BreathingCycleState.Phase.INHALE -> "Breathe in gently"
    BreathingCycleState.Phase.HOLD -> "Stay soft and still"
    BreathingCycleState.Phase.EXHALE -> "Let the breath out slowly"
}

/** Maps phase progress to Nori's chest/body scale. */
private fun visualScaleFor(phase: BreathingCycleState.Phase, fraction: Float): Float {
    val minScale = 0.88f
    val maxScale = 1.04f
    return when (phase) {
        BreathingCycleState.Phase.INHALE -> minScale + (maxScale - minScale) * fraction
        BreathingCycleState.Phase.HOLD -> maxScale
        BreathingCycleState.Phase.EXHALE -> maxScale - (maxScale - minScale) * fraction
    }
}
