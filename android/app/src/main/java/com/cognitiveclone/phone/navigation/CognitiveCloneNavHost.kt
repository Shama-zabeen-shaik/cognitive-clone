package com.cognitiveclone.phone.navigation

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.History
import androidx.compose.material.icons.filled.Person
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.cognitiveclone.phone.feature.connection.ConnectionScreen
import com.cognitiveclone.phone.feature.diagnostics.DiagnosticsScreen
import com.cognitiveclone.phone.feature.intervention.BreathingScreen
import com.cognitiveclone.phone.feature.intervention.FocusModeScreen
import com.cognitiveclone.phone.feature.intervention.RecoveryModeScreen
import com.cognitiveclone.phone.feature.onboarding.OnboardingScreen
import com.cognitiveclone.phone.feature.onboarding.PermissionsScreen
import com.cognitiveclone.phone.feature.settings.SettingsScreen
import com.cognitiveclone.phone.home.AppLaunchViewModel
import com.cognitiveclone.phone.home.CompanionHomeScreen
import com.cognitiveclone.phone.home.CompanionSettingsScreen
import com.cognitiveclone.phone.home.LaunchDestination
import com.cognitiveclone.phone.home.MomentsScreen

object CognitiveCloneDestinations {
    const val LAUNCH = "launch"
    const val ONBOARDING = "onboarding"
    const val MAIN = "main"

    const val NOW = "now"
    const val MOMENTS = "moments"
    const val PROFILE = "profile"

    const val ADVANCED_CONNECTION = "advanced/connection"
    const val ADVANCED_PERMISSIONS = "advanced/permissions"
    const val ADVANCED_DIAGNOSTICS = "advanced/diagnostics"
    const val ADVANCED_SETTINGS = "advanced/settings"

    const val BREATHING = "breathing/{commandId}"
    const val FOCUS_MODE = "focus/{commandId}"
    const val RECOVERY_MODE = "recovery/{commandId}"

    fun breathing(commandId: String) = "breathing/$commandId"
    fun focusMode(commandId: String) = "focus/$commandId"
    fun recoveryMode(commandId: String) = "recovery/$commandId"
}

private data class BottomTab(
    val route: String,
    val label: String,
    val icon: androidx.compose.ui.graphics.vector.ImageVector,
)

private val BOTTOM_TABS = listOf(
    BottomTab(CognitiveCloneDestinations.NOW, "Now", Icons.Filled.AutoAwesome),
    BottomTab(CognitiveCloneDestinations.MOMENTS, "Moments", Icons.Filled.History),
    BottomTab(CognitiveCloneDestinations.PROFILE, "You", Icons.Filled.Person),
)

@Composable
fun CognitiveCloneNavHost(
    navController: NavHostController = rememberNavController(),
    onStartSensingRequested: () -> Unit = {},
    onStopSensingRequested: () -> Unit = {},
) {
    NavHost(navController = navController, startDestination = CognitiveCloneDestinations.LAUNCH) {
        composable(CognitiveCloneDestinations.LAUNCH) {
            LaunchGate(
                onDestinationReady = { destination ->
                    navController.navigate(destination) {
                        popUpTo(CognitiveCloneDestinations.LAUNCH) { inclusive = true }
                    }
                },
            )
        }

        composable(CognitiveCloneDestinations.ONBOARDING) {
            OnboardingScreen(
                onOnboardingComplete = {
                    navController.navigate(CognitiveCloneDestinations.MAIN) {
                        popUpTo(CognitiveCloneDestinations.ONBOARDING) { inclusive = true }
                    }
                },
            )
        }

        composable(CognitiveCloneDestinations.MAIN) {
            MainScaffold(rootNavController = navController)
        }

        composable(CognitiveCloneDestinations.ADVANCED_CONNECTION) { ConnectionScreen() }
        composable(CognitiveCloneDestinations.ADVANCED_PERMISSIONS) { PermissionsScreen() }
        composable(CognitiveCloneDestinations.ADVANCED_DIAGNOSTICS) { DiagnosticsScreen() }
        composable(CognitiveCloneDestinations.ADVANCED_SETTINGS) {
            SettingsScreen(
                onStartSensingRequested = onStartSensingRequested,
                onStopSensingRequested = onStopSensingRequested,
            )
        }

        composable(CognitiveCloneDestinations.BREATHING, arguments = listOf(navArgument("commandId") { })) { entry ->
            BreathingScreen(entry.arguments?.getString("commandId").orEmpty(), onDone = { navController.popBackStack() })
        }
        composable(CognitiveCloneDestinations.FOCUS_MODE, arguments = listOf(navArgument("commandId") { })) { entry ->
            FocusModeScreen(entry.arguments?.getString("commandId").orEmpty(), onDone = { navController.popBackStack() })
        }
        composable(CognitiveCloneDestinations.RECOVERY_MODE, arguments = listOf(navArgument("commandId") { })) { entry ->
            RecoveryModeScreen(entry.arguments?.getString("commandId").orEmpty(), onDone = { navController.popBackStack() })
        }
    }
}

@Composable
private fun LaunchGate(
    onDestinationReady: (String) -> Unit,
    viewModel: AppLaunchViewModel = hiltViewModel(),
) {
    val destination by viewModel.destination.collectAsStateWithLifecycle()
    LaunchedEffect(destination) {
        when (destination) {
            LaunchDestination.MAIN -> onDestinationReady(CognitiveCloneDestinations.MAIN)
            LaunchDestination.ONBOARDING -> onDestinationReady(CognitiveCloneDestinations.ONBOARDING)
            LaunchDestination.CHECKING -> Unit
        }
    }
    Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background), contentAlignment = Alignment.Center) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Box(Modifier.size(54.dp).background(MaterialTheme.colorScheme.primary, CircleShape), contentAlignment = Alignment.Center) {
                Icon(Icons.Filled.AutoAwesome, null, tint = Color.White)
            }
            Text("Seventh Sense", style = MaterialTheme.typography.titleLarge)
        }
    }
}

@Composable
private fun MainScaffold(rootNavController: NavHostController) {
    val tabNavController = rememberNavController()
    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        bottomBar = {
            val entry by tabNavController.currentBackStackEntryAsState()
            val currentRoute = entry?.destination?.route
            NavigationBar(containerColor = Color(0xFFFBFBF7), tonalElevation = 0.dp) {
                BOTTOM_TABS.forEach { tab ->
                    NavigationBarItem(
                        selected = currentRoute == tab.route,
                        onClick = {
                            tabNavController.navigate(tab.route) {
                                popUpTo(tabNavController.graph.findStartDestination().id) { saveState = true }
                                launchSingleTop = true
                                restoreState = true
                            }
                        },
                        icon = { Icon(tab.icon, contentDescription = tab.label) },
                        label = { Text(tab.label) },
                        colors = NavigationBarItemDefaults.colors(
                            selectedIconColor = MaterialTheme.colorScheme.primary,
                            selectedTextColor = MaterialTheme.colorScheme.primary,
                            indicatorColor = MaterialTheme.colorScheme.primaryContainer,
                        ),
                    )
                }
            }
        },
    ) { padding ->
        NavHost(
            navController = tabNavController,
            startDestination = CognitiveCloneDestinations.NOW,
            modifier = Modifier.padding(padding),
        ) {
            composable(CognitiveCloneDestinations.NOW) {
                CompanionHomeScreen(
                    onStartBreathing = { rootNavController.navigate(CognitiveCloneDestinations.breathing("local-breathing")) },
                    onStartRecovery = { rootNavController.navigate(CognitiveCloneDestinations.recoveryMode("local-recovery")) },
                    onOpenMoments = { tabNavController.navigate(CognitiveCloneDestinations.MOMENTS) },
                )
            }
            composable(CognitiveCloneDestinations.MOMENTS) { MomentsScreen() }
            composable(CognitiveCloneDestinations.PROFILE) {
                CompanionSettingsScreen(
                    onOpenConnection = { rootNavController.navigate(CognitiveCloneDestinations.ADVANCED_CONNECTION) },
                    onOpenPermissions = { rootNavController.navigate(CognitiveCloneDestinations.ADVANCED_PERMISSIONS) },
                    onOpenDiagnostics = { rootNavController.navigate(CognitiveCloneDestinations.ADVANCED_DIAGNOSTICS) },
                    onOpenTechnicalSettings = { rootNavController.navigate(CognitiveCloneDestinations.ADVANCED_SETTINGS) },
                )
            }
        }
    }
}
