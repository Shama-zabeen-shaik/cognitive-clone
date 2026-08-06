package com.cognitiveclone.phone

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Surface
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.core.content.ContextCompat
import com.cognitiveclone.phone.navigation.CognitiveCloneNavHost
import com.cognitiveclone.phone.service.SensingForegroundService
import com.cognitiveclone.phone.ui.theme.SeventhSenseTheme
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    private var pendingBreathingCommandId by mutableStateOf<String?>(null)

    private val notificationPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) {
        // Sensing remains usable if the user declines; Android will surface
        // the foreground service in Active apps instead of the notification tray.
        SensingForegroundService.start(this)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            SeventhSenseTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    CognitiveCloneNavHost(
                        pendingBreathingCommandId = pendingBreathingCommandId,
                        onPendingBreathingHandled = { pendingBreathingCommandId = null },
                        onStartSensingRequested = ::startSensingWithNotificationPermission,
                        onStopSensingRequested = { SensingForegroundService.stop(this) },
                    )
                }
            }
        }
        handleDevDeepLink(intent)
        handleBreathingIntent(intent)
    }

    private fun startSensingWithNotificationPermission() {
        val needsNotificationPermission = Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.POST_NOTIFICATIONS,
            ) != PackageManager.PERMISSION_GRANTED

        if (needsNotificationPermission) {
            notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        } else {
            SensingForegroundService.start(this)
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleDevDeepLink(intent)
        handleBreathingIntent(intent)
    }

    /**
     * Handles `cognitiveclone://dev/start-sensing`, a dev-only deep link
     * that lets `scripts/setup_android.*` start the foreground sensing
     * session over ADB without any manual tap. See AndroidManifest.xml.
     */
    private fun handleDevDeepLink(intent: Intent) {
        val uri = intent.data ?: return
        if (uri.scheme == "cognitiveclone" && uri.host == "dev" && uri.pathSegments.firstOrNull() == "start-sensing") {
            startSensingWithNotificationPermission()
        }
    }

    private fun handleBreathingIntent(intent: Intent) {
        if (intent.action != ACTION_START_BREATHING) return
        pendingBreathingCommandId = intent.getStringExtra(EXTRA_BREATHING_COMMAND_ID)
    }

    companion object {
        private const val ACTION_START_BREATHING = "com.cognitiveclone.phone.action.START_BREATHING"
        private const val EXTRA_BREATHING_COMMAND_ID = "breathing_command_id"

        fun breathingIntent(context: Context, commandId: String): Intent =
            Intent(context, MainActivity::class.java)
                .setAction(ACTION_START_BREATHING)
                .putExtra(EXTRA_BREATHING_COMMAND_ID, commandId)
                .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
    }
}
