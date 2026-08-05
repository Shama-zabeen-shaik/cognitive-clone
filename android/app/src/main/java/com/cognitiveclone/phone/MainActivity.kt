package com.cognitiveclone.phone

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.ui.Modifier
import com.cognitiveclone.phone.navigation.CognitiveCloneNavHost
import com.cognitiveclone.phone.service.SensingForegroundService
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    CognitiveCloneNavHost(
                        onStartSensingRequested = { SensingForegroundService.start(this) },
                        onStopSensingRequested = { SensingForegroundService.stop(this) },
                    )
                }
            }
        }
        handleDevDeepLink(intent)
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
            SensingForegroundService.start(this)
        }
    }
}
