package com.cognitiveclone.phone.feature.intervention

import android.media.MediaPlayer
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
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
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle

enum class RecoveryStyle(val persistedValue: String, val title: String, val subtitle: String) {
    QUIET("quiet", "Quiet", "A soft original instrumental and gentle Nori sway"),
    ENERGIZING("energizing", "Social & energizing", "A bright original rock loop and Nori's mini band"),
}

/**
 * Music recovery experience. Audio is bundled and original, starts only
 * after a tap, and the preferred style is remembered on this phone.
 */
@Composable
fun RecoveryModeScreen(
    commandId: String,
    onDone: () -> Unit = {},
    viewModel: SimpleInterventionViewModel = hiltViewModel(),
) {
    LaunchedEffect(commandId) { viewModel.start(commandId) }
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    LaunchedEffect(state.isDone) { if (state.isDone) onDone() }

    val context = LocalContext.current
    val preferences = remember(context) {
        context.getSharedPreferences("seventh_sense_profile", 0)
    }
    var selectedStyle by remember {
        mutableStateOf(
            if (preferences.getString("recovery_style", RecoveryStyle.QUIET.persistedValue) == RecoveryStyle.ENERGIZING.persistedValue) {
                RecoveryStyle.ENERGIZING
            } else {
                RecoveryStyle.QUIET
            },
        )
    }
    var isPlaying by remember { mutableStateOf(false) }

    DisposableEffect(isPlaying, selectedStyle) {
        val player = if (isPlaying) {
            MediaPlayer.create(
                context,
                if (selectedStyle == RecoveryStyle.QUIET) R.raw.nori_calm_loop else R.raw.nori_rock_loop,
            )?.apply {
                isLooping = true
                setVolume(if (selectedStyle == RecoveryStyle.QUIET) 0.45f else 0.58f, if (selectedStyle == RecoveryStyle.QUIET) 0.45f else 0.58f)
                start()
            }
        } else {
            null
        }
        onDispose {
            player?.stop()
            player?.release()
        }
    }

    Scaffold(containerColor = MaterialTheme.colorScheme.background) { paddingValues ->
        Column(
            modifier = Modifier
                .padding(paddingValues)
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 22.dp, vertical = 20.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(
                "NORI'S RECOVERY ROOM",
                color = MaterialTheme.colorScheme.primary,
                fontWeight = FontWeight.Bold,
                fontSize = 10.sp,
                letterSpacing = 1.7.sp,
            )
            Text(
                if (selectedStyle == RecoveryStyle.QUIET) "A calm song, just for this pause." else "A little energy can reset the room.",
                style = MaterialTheme.typography.headlineMedium,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(top = 9.dp),
            )
            Text(
                "Your preferred mode is selected below. Music never starts without your tap.",
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(top = 8.dp, bottom = 4.dp),
            )

            NoriCompanion(
                mode = if (selectedStyle == RecoveryStyle.QUIET) {
                    NoriAnimationMode.CALM_SINGING
                } else {
                    NoriAnimationMode.ROCK_BAND
                },
                modifier = Modifier.size(286.dp),
            )

            Text(
                if (isPlaying) {
                    if (selectedStyle == RecoveryStyle.QUIET) "Nori is humming a calm original melody" else "Nori's tiny rock band is playing"
                } else {
                    "Choose your energy, then press play"
                },
                style = MaterialTheme.typography.titleLarge,
                textAlign = TextAlign.Center,
            )

            Row(
                modifier = Modifier.fillMaxWidth().padding(top = 18.dp),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                RecoveryStyle.entries.forEach { style ->
                    val selected = style == selectedStyle
                    Column(
                        modifier = Modifier
                            .weight(1f)
                            .background(
                                if (selected) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface,
                                RoundedCornerShape(17.dp),
                            )
                            .border(
                                1.dp,
                                if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant,
                                RoundedCornerShape(17.dp),
                            )
                            .clickable {
                                isPlaying = false
                                selectedStyle = style
                                preferences.edit().putString("recovery_style", style.persistedValue).apply()
                            }
                            .padding(15.dp),
                    ) {
                        Text(style.title, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                        Text(
                            style.subtitle,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            fontSize = 10.sp,
                            lineHeight = 14.sp,
                            modifier = Modifier.padding(top = 5.dp),
                        )
                    }
                }
            }

            Button(
                onClick = { isPlaying = !isPlaying },
                modifier = Modifier.fillMaxWidth().padding(top = 18.dp),
            ) {
                Text(if (isPlaying) "Pause music" else if (selectedStyle == RecoveryStyle.QUIET) "Play calm song" else "Start Nori's rock set")
            }
            Spacer(Modifier.height(9.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                OutlinedButton(onClick = {
                    isPlaying = false
                    viewModel.cancel()
                }) { Text("Not now") }
                OutlinedButton(onClick = {
                    isPlaying = false
                    viewModel.complete()
                }) { Text("I feel ready") }
            }
        }
    }
}
