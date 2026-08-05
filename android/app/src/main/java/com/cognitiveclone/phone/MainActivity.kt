package com.cognitiveclone.phone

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
    }
}
