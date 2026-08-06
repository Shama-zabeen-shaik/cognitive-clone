package com.cognitiveclone.watch

import android.Manifest
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.util.Locale

class MainActivity : ComponentActivity() {
    private val permissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { WatchSensingService.start(this) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        intent.getStringExtra(WatchEndpointStore.EXTRA_ENDPOINT)?.let {
            WatchEndpointStore(this).save(it)
        }
        setContent { SeventhSenseWatchApp() }
    }

    private fun startSensing() {
        val permissions = buildList {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) add(Manifest.permission.ACTIVITY_RECOGNITION)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) add(Manifest.permission.POST_NOTIFICATIONS)
            if (Build.VERSION.SDK_INT >= 36) {
                add(READ_HEART_RATE_PERMISSION)
                add(READ_SKIN_TEMPERATURE_PERMISSION)
            } else {
                add(Manifest.permission.BODY_SENSORS)
            }
        }
        if (permissions.isEmpty()) WatchSensingService.start(this)
        else permissionLauncher.launch(permissions.toTypedArray())
    }

    @Composable
    private fun SeventhSenseWatchApp() {
        val state by WatchSensingService.state.collectAsState()
        val background = Color(0xFF11130F)
        val panel = Color(0xFF1C201A)
        val gold = Color(0xFFD6AD61)
        val sage = Color(0xFF87A995)
        MaterialTheme(colorScheme = darkColorScheme(background = background, surface = panel, primary = gold)) {
            Surface(modifier = Modifier.fillMaxSize(), color = background) {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .verticalScroll(rememberScrollState())
                        .padding(horizontal = 20.dp, vertical = 18.dp),
                    verticalArrangement = Arrangement.Top,
                ) {
                    Text("SEVENTH SENSE", color = gold, fontSize = 11.sp, letterSpacing = 2.sp)
                    Spacer(Modifier.height(6.dp))
                    Text(
                        if (state.connection == WatchSocketClient.ConnectionState.LIVE) "In sync" else "Your private signal",
                        color = Color(0xFFF4F0E6),
                        fontSize = 27.sp,
                        fontFamily = FontFamily.Serif,
                        fontWeight = FontWeight.Medium,
                    )
                    Spacer(Modifier.height(16.dp))
                    Box(
                        modifier = Modifier.fillMaxWidth().background(panel, RoundedCornerShape(22.dp)).padding(16.dp)
                    ) {
                        Column {
                            Metric("CONNECTION", state.connection.name.lowercase().replaceFirstChar { it.uppercase() }, if (state.connection == WatchSocketClient.ConnectionState.LIVE) sage else gold)
                            Spacer(Modifier.height(12.dp))
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Metric("ACTIVITY", "${(state.activityLevel * 100).toInt()}%", Color(0xFFF4F0E6))
                                Metric(
                                    "SKIN TEMP",
                                    state.skinTemperatureCelsius?.let {
                                        String.format(Locale.US, "%.1f°C", it)
                                    } ?: skinTemperatureStatusLabel(state.skinTemperatureStatus),
                                    if (state.skinTemperatureCelsius == null) gold else sage,
                                    Alignment.End,
                                )
                            }
                            Spacer(Modifier.height(12.dp))
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Metric(
                                    "HEART RATE",
                                    state.heartRateBpm?.let { "${it.toInt()} BPM" } ?: heartRateStatusLabel(state.heartRateStatus),
                                    if (state.heartRateBpm == null) gold else sage,
                                )
                                Metric("HR QUALITY", "${(state.heartRateQuality * 100).toInt()}%", Color(0xFFF4F0E6), Alignment.End)
                            }
                            Spacer(Modifier.height(12.dp))
                            Metric("PERSONAL BASELINE", "${(state.baselineMaturity * 100).toInt()}% learned", sage)
                        }
                    }
                    state.intervention?.let {
                        Spacer(Modifier.height(10.dp))
                        Text("Guidance active • ${it.lowercase().replace('_', ' ')}", color = sage, fontSize = 12.sp)
                    }
                    Spacer(Modifier.height(16.dp))
                    Button(
                        onClick = { if (state.serviceActive) WatchSensingService.stop(this@MainActivity) else startSensing() },
                        modifier = Modifier.fillMaxWidth().height(48.dp),
                        shape = RoundedCornerShape(18.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = if (state.serviceActive) panel else gold),
                    ) {
                        Text(if (state.serviceActive) "Pause sensing" else "Begin sensing", color = if (state.serviceActive) gold else background)
                    }
                    Spacer(Modifier.height(8.dp))
                    Text(
                        if (state.queueSize > 0) "${state.queueSize} private updates safely buffered" else "Raw sensor data stays on this watch",
                        color = Color(0xFF8F9489),
                        fontSize = 10.sp,
                        modifier = Modifier.align(Alignment.CenterHorizontally),
                    )
                }
            }
        }
    }

    @Composable
    private fun Metric(label: String, value: String, valueColor: Color, alignment: Alignment.Horizontal = Alignment.Start) {
        Column(horizontalAlignment = alignment) {
            Text(label, color = Color(0xFF7F8579), fontSize = 9.sp, letterSpacing = 1.sp)
            Text(value, color = valueColor, fontSize = 14.sp, fontWeight = FontWeight.Medium)
        }
    }

    private fun heartRateStatusLabel(status: String): String = when (status) {
        "collecting_ppg" -> "Collecting"
        "checking_heart_rate" -> "Checking sensor"
        "collecting_heart_rate" -> "Reading pulse"
        "heart_rate_stale" -> "Check watch fit"
        "health_services_unavailable" -> "HR unavailable"
        "health_services_error" -> "Restart sensing"
        "motion_artifact" -> "Hold still"
        "flat_signal" -> "Check fit"
        "ppg_registration_failed" -> "Permission needed"
        "ppg_api_unavailable" -> "Aspen API needed"
        else -> "Unavailable"
    }

    private fun skinTemperatureStatusLabel(status: String): String = when (status) {
        "connecting", "starting" -> "Connecting"
        "collecting" -> "Reading skin"
        "stale" -> "Check watch fit"
        "permission_error" -> "Permission needed"
        "unsupported" -> "Unavailable"
        "sdk_policy_error" -> "Dev mode needed"
        else -> "Unavailable"
    }

    companion object {
        private const val READ_HEART_RATE_PERMISSION = "android.permission.health.READ_HEART_RATE"
        private const val READ_SKIN_TEMPERATURE_PERMISSION = "android.permission.health.READ_SKIN_TEMPERATURE"
    }
}
