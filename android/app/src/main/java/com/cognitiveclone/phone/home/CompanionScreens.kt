package com.cognitiveclone.phone.home

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowForward
import androidx.compose.material.icons.filled.Bedtime
import androidx.compose.material.icons.filled.Bluetooth
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.Devices
import androidx.compose.material.icons.filled.GraphicEq
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.MusicNote
import androidx.compose.material.icons.filled.SelfImprovement
import androidx.compose.material.icons.filled.Tune
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.cognitiveclone.phone.feature.intervention.NoriAnimationMode
import com.cognitiveclone.phone.feature.intervention.NoriCompanion
import com.cognitiveclone.phone.feature.intervention.NoriExpression
import com.cognitiveclone.phone.feature.intervention.RecoveryStyle
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

private val Forest = Color(0xFF234E42)
private val WarmCream = Color(0xFFF6F3EC)
private val Terracotta = Color(0xFFB56B43)
private val SoftGold = Color(0xFFD8B677)

@Composable
fun CompanionHomeScreen(
    onStartBreathing: () -> Unit,
    onStartRecovery: () -> Unit,
    onOpenMoments: () -> Unit,
    viewModel: CompanionHomeViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val load = state.cognitiveLoad
    val message = when {
        load == null -> "I’m listening for the signals around you."
        load >= 70 -> "It looks like a lot is competing for your attention. We can soften the next few minutes."
        load >= 45 -> "You’re carrying a little more than usual. A short reset is ready whenever you are."
        else -> "Things look steady. I’ll stay close without interrupting."
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize().background(WarmCream),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 20.dp, vertical = 18.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.weight(1f)) {
                    Text("SEVENTH SENSE", color = Forest, fontWeight = FontWeight.Bold, fontSize = 10.sp, letterSpacing = 1.8.sp)
                    Text("A quieter way through.", style = MaterialTheme.typography.headlineMedium, modifier = Modifier.padding(top = 4.dp))
                }
                LivePill(connected = state.phoneConnected)
            }
        }

        item {
            Card(
                shape = RoundedCornerShape(30.dp),
                colors = CardDefaults.cardColors(containerColor = Forest),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(Modifier.padding(20.dp)) {
                    Text("HOW THINGS FEEL RIGHT NOW", color = Color.White.copy(alpha = .64f), fontSize = 9.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.5.sp)
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
                        Column(modifier = Modifier.weight(1f)) {
                            Row(verticalAlignment = Alignment.Bottom) {
                                Text(load?.toString() ?: "—", color = Color.White, fontFamily = androidx.compose.ui.text.font.FontFamily.Serif, fontSize = 60.sp, lineHeight = 62.sp)
                                Text(" / 100", color = Color.White.copy(alpha = .65f), modifier = Modifier.padding(bottom = 11.dp))
                            }
                            Text(state.stateLabel, color = SoftGold, fontWeight = FontWeight.SemiBold, fontSize = 15.sp)
                        }
                        NoriCompanion(
                            mode = NoriAnimationMode.BREATHING,
                            breathScale = if ((load ?: 0) >= 70) 1.04f else 1f,
                            expression = when {
                                load == null -> NoriExpression.CALM
                                load >= 72 -> NoriExpression.CONCERNED
                                load >= 52 -> NoriExpression.ATTENTIVE
                                else -> NoriExpression.CALM
                            },
                            modifier = Modifier.size(154.dp),
                        )
                    }
                    Text("Nori", color = SoftGold, fontWeight = FontWeight.Bold, fontSize = 12.sp)
                    Text(message, color = Color.White, fontSize = 17.sp, lineHeight = 24.sp, modifier = Modifier.padding(top = 4.dp))
                }
            }
        }

        item {
            Text("Choose what would help", style = MaterialTheme.typography.titleLarge)
            Text("You’re always in control. Nothing starts without your tap.", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(top = 3.dp))
        }

        item {
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                SupportAction(
                    title = "Breathe with Nori",
                    subtitle = "A guided 60-second reset",
                    icon = Icons.Filled.SelfImprovement,
                    onClick = onStartBreathing,
                    modifier = Modifier.weight(1f),
                    emphasized = true,
                )
                SupportAction(
                    title = "Change the energy",
                    subtitle = "Calm or energizing music",
                    icon = Icons.Filled.MusicNote,
                    onClick = onStartRecovery,
                    modifier = Modifier.weight(1f),
                )
            }
        }

        item {
            Card(shape = RoundedCornerShape(22.dp), colors = CardDefaults.cardColors(containerColor = Color.White)) {
                Column(Modifier.padding(17.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Filled.Devices, null, tint = Forest)
                        Text("Your constellation", fontWeight = FontWeight.Bold, fontSize = 16.sp, modifier = Modifier.padding(start = 9.dp).weight(1f))
                        Text("${state.connectedDevices.size}/${state.expectedDeviceCount} live", color = if (state.connectedDevices.isNotEmpty()) Forest else Terracotta, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                    }
                    Text(
                        if (state.connectedDevices.isEmpty()) "Laptop context is available; companion devices are reconnecting."
                        else state.connectedDevices.joinToString(" · "),
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        fontSize = 12.sp,
                        lineHeight = 17.sp,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.padding(top = 9.dp),
                    )
                }
            }
        }

        if (state.contributingFactors.isNotEmpty()) {
            item {
                Column {
                    Text("Quietly informing this estimate", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                    state.contributingFactors.forEach { factor ->
                        Text("• ${factor.replaceFirstChar { it.uppercase() }}", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(top = 4.dp))
                    }
                }
            }
        }

        item {
            OutlinedButton(onClick = onOpenMoments, modifier = Modifier.fillMaxWidth()) {
                Text("See past moments")
                Spacer(Modifier.weight(1f))
                Icon(Icons.Filled.ArrowForward, null, modifier = Modifier.size(18.dp))
            }
        }
    }
}

@Composable
private fun LivePill(connected: Boolean) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier.background(Color.White, CircleShape).padding(horizontal = 11.dp, vertical = 7.dp),
    ) {
        Box(Modifier.size(7.dp).background(if (connected) Color(0xFF4F8B75) else Terracotta, CircleShape))
        Text(if (connected) "Live" else "Reconnecting", fontSize = 10.sp, fontWeight = FontWeight.Bold, modifier = Modifier.padding(start = 6.dp))
    }
}

@Composable
private fun SupportAction(
    title: String,
    subtitle: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    emphasized: Boolean = false,
) {
    val background = if (emphasized) MaterialTheme.colorScheme.primaryContainer else Color.White
    Column(
        modifier = modifier
            .height(146.dp)
            .background(background, RoundedCornerShape(22.dp))
            .border(1.dp, if (emphasized) Forest.copy(alpha = .25f) else MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(22.dp))
            .clickable(onClick = onClick)
            .padding(15.dp),
        verticalArrangement = Arrangement.SpaceBetween,
    ) {
        Icon(icon, null, tint = if (emphasized) Forest else Terracotta, modifier = Modifier.size(28.dp))
        Column {
            Text(title, fontWeight = FontWeight.Bold, fontSize = 14.sp, lineHeight = 18.sp)
            Text(subtitle, color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 10.sp, lineHeight = 14.sp, modifier = Modifier.padding(top = 3.dp))
        }
    }
}

@Composable
fun MomentsScreen(viewModel: MomentsViewModel = hiltViewModel()) {
    val moments by viewModel.moments.collectAsStateWithLifecycle()
    LazyColumn(
        modifier = Modifier.fillMaxSize().background(WarmCream),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Text("MOMENTS", color = Forest, fontWeight = FontWeight.Bold, fontSize = 10.sp, letterSpacing = 1.8.sp)
            Text("The pauses that helped.", style = MaterialTheme.typography.headlineMedium, modifier = Modifier.padding(top = 5.dp))
            Text("A private history of support offered by Seventh Sense—not a diagnosis or judgment.", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, lineHeight = 18.sp, modifier = Modifier.padding(top = 7.dp, bottom = 8.dp))
        }
        if (moments.isEmpty()) {
            item {
                Card(shape = RoundedCornerShape(26.dp), colors = CardDefaults.cardColors(containerColor = Color.White)) {
                    Column(Modifier.fillMaxWidth().padding(28.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                        Icon(Icons.Filled.Bedtime, null, tint = Forest, modifier = Modifier.size(38.dp))
                        Text("No support moments yet", style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center, modifier = Modifier.padding(top = 14.dp))
                        Text("When Nori helps you through a reset, the moment will appear here.", color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = TextAlign.Center, modifier = Modifier.padding(top = 7.dp))
                    }
                }
            }
        } else {
            items(moments, key = { it.id }) { moment ->
                Card(shape = RoundedCornerShape(22.dp), colors = CardDefaults.cardColors(containerColor = Color.White)) {
                    Column(Modifier.padding(17.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(moment.title, fontWeight = FontWeight.Bold, fontSize = 16.sp, modifier = Modifier.weight(1f))
                            Text(moment.status.lowercase().replaceFirstChar { it.uppercase() }, color = Forest, fontSize = 10.sp, fontWeight = FontWeight.Bold)
                        }
                        Text(moment.description, color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, lineHeight = 18.sp, modifier = Modifier.padding(top = 7.dp))
                        Text(formatMomentTime(moment.occurredAtEpochMs), color = Terracotta, fontSize = 10.sp, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 11.dp))
                    }
                }
            }
        }
    }
}

@Composable
fun CompanionSettingsScreen(
    onOpenConnection: () -> Unit,
    onOpenPermissions: () -> Unit,
    onOpenDiagnostics: () -> Unit,
    onOpenTechnicalSettings: () -> Unit,
) {
    val context = LocalContext.current
    val prefs = remember { context.getSharedPreferences("seventh_sense_profile", 0) }
    var name by remember { mutableStateOf(prefs.getString("display_name", "") ?: "") }
    var style by remember {
        mutableStateOf(
            if (prefs.getString("recovery_style", RecoveryStyle.QUIET.persistedValue) == RecoveryStyle.ENERGIZING.persistedValue) RecoveryStyle.ENERGIZING else RecoveryStyle.QUIET,
        )
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize().background(WarmCream),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item {
            Text("YOUR SPACE", color = Forest, fontWeight = FontWeight.Bold, fontSize = 10.sp, letterSpacing = 1.8.sp)
            Text("Make support feel like yours.", style = MaterialTheme.typography.headlineMedium, modifier = Modifier.padding(top = 5.dp))
        }
        item {
            Card(shape = RoundedCornerShape(24.dp), colors = CardDefaults.cardColors(containerColor = Color.White)) {
                Column(Modifier.padding(18.dp)) {
                    Text("Profile", fontWeight = FontWeight.Bold, fontSize = 17.sp)
                    OutlinedTextField(
                        value = name,
                        onValueChange = {
                            name = it
                            prefs.edit().putString("display_name", it).apply()
                        },
                        label = { Text("What should Nori call you?") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth().padding(top = 10.dp),
                    )
                }
            }
        }
        item {
            Text("Preferred recovery mode", style = MaterialTheme.typography.titleLarge)
            Text("This choice changes the music and Nori’s movement whenever you open recovery.", color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 12.sp, modifier = Modifier.padding(top = 4.dp))
        }
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                RecoveryStyle.entries.forEach { option ->
                    val selected = option == style
                    Column(
                        modifier = Modifier.weight(1f)
                            .background(if (selected) MaterialTheme.colorScheme.primaryContainer else Color.White, RoundedCornerShape(20.dp))
                            .border(1.dp, if (selected) Forest else MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(20.dp))
                            .clickable {
                                style = option
                                prefs.edit().putString("recovery_style", option.persistedValue).apply()
                            }
                            .padding(15.dp),
                    ) {
                        Icon(if (option == RecoveryStyle.QUIET) Icons.Filled.GraphicEq else Icons.Filled.MusicNote, null, tint = if (selected) Forest else Terracotta)
                        Text(option.title, fontWeight = FontWeight.Bold, fontSize = 13.sp, modifier = Modifier.padding(top = 12.dp))
                        Text(option.subtitle, color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 10.sp, lineHeight = 14.sp, modifier = Modifier.padding(top = 4.dp))
                    }
                }
            }
        }
        item {
            Card(shape = RoundedCornerShape(22.dp), colors = CardDefaults.cardColors(containerColor = Forest)) {
                Row(Modifier.padding(17.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Filled.Lock, null, tint = SoftGold)
                    Column(Modifier.padding(start = 12.dp)) {
                        Text("Privacy by design", color = Color.White, fontWeight = FontWeight.Bold)
                        Text("Derived signals stay on your devices and local network. Raw camera frames are not retained.", color = Color.White.copy(alpha = .72f), fontSize = 11.sp, lineHeight = 16.sp, modifier = Modifier.padding(top = 3.dp))
                    }
                }
            }
        }
        item { Text("Advanced", style = MaterialTheme.typography.titleLarge, modifier = Modifier.padding(top = 5.dp)) }
        item { AdvancedRow("Device connection", Icons.Filled.Bluetooth, onOpenConnection) }
        item { AdvancedRow("Signal permissions", Icons.Filled.Lock, onOpenPermissions) }
        item { AdvancedRow("Diagnostics", Icons.Filled.GraphicEq, onOpenDiagnostics) }
        item { AdvancedRow("Technical settings", Icons.Filled.Tune, onOpenTechnicalSettings) }
    }
}

@Composable
private fun AdvancedRow(label: String, icon: androidx.compose.ui.graphics.vector.ImageVector, onClick: () -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().background(Color.White, RoundedCornerShape(17.dp)).clickable(onClick = onClick).padding(15.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, null, tint = Forest, modifier = Modifier.size(21.dp))
        Text(label, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(start = 11.dp).weight(1f))
        Icon(Icons.Filled.ChevronRight, null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

private fun formatMomentTime(epochMs: Long): String =
    SimpleDateFormat("MMM d · h:mm a", Locale.getDefault()).format(Date(epochMs))
