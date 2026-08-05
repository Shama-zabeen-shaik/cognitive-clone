package com.cognitiveclone.phone

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Surface
import androidx.compose.ui.Modifier
import androidx.core.content.ContextCompat
import com.cognitiveclone.phone.navigation.CognitiveCloneNavHost
import com.cognitiveclone.phone.service.SensingForegroundService
import com.cognitiveclone.phone.ui.theme.SeventhSenseTheme
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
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
                        onStartSensingRequested = ::startSensingWithNotificationPermission,
                        onStopSensingRequested = { SensingForegroundService.stop(this) },
                    )
                }
            }
        }
        handleDevDeepLink(intent)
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
}
