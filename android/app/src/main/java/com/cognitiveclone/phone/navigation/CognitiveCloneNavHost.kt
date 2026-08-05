package com.cognitiveclone.phone.navigation

import androidx.compose.runtime.Composable
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.cognitiveclone.phone.feature.connection.ConnectionScreen

object CognitiveCloneDestinations {
    const val CONNECTION = "connection"
}

/**
 * Single-route nav host for this pass — `feature-connection`'s stub screen
 * is the only destination. Later passes add onboarding/context/check-in/
 * intervention/diagnostics/settings routes alongside their feature modules.
 */
@Composable
fun CognitiveCloneNavHost(navController: NavHostController = rememberNavController()) {
    NavHost(navController = navController, startDestination = CognitiveCloneDestinations.CONNECTION) {
        composable(CognitiveCloneDestinations.CONNECTION) {
            ConnectionScreen()
        }
    }
}
