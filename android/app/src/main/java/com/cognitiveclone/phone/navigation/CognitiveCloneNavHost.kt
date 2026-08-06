package com.cognitiveclone.phone.navigation

import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Cable
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Insights
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.Settings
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
import androidx.compose.ui.Modifier
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.cognitiveclone.phone.feature.checkin.CheckInScreen
import com.cognitiveclone.phone.feature.connection.ConnectionScreen
import com.cognitiveclone.phone.feature.context.LiveContextScreen
import com.cognitiveclone.phone.feature.diagnostics.DiagnosticsScreen
import com.cognitiveclone.phone.feature.intervention.BreathingScreen
import com.cognitiveclone.phone.feature.intervention.FocusModeScreen
import com.cognitiveclone.phone.feature.intervention.InterventionsListScreen
import com.cognitiveclone.phone.feature.intervention.RecoveryModeScreen
import com.cognitiveclone.phone.feature.onboarding.OnboardingScreen
import com.cognitiveclone.phone.feature.onboarding.PermissionsScreen
import com.cognitiveclone.phone.feature.settings.SettingsScreen

object CognitiveCloneDestinations {
    const val ONBOARDING = "onboarding"
    const val MAIN = "main"

    // Bottom-nav tabs (nested under MAIN)
    const val CONNECTION = "connection"
    const val PERMISSIONS = "permissions"
    const val CONTEXT = "context"
    const val CHECKIN = "checkin"
    const val INTERVENTIONS = "interventions"
    const val DIAGNOSTICS = "diagnostics"
    const val SETTINGS = "settings"

    // Detail routes, pushed on top of MAIN from the Interventions tab
    const val BREATHING = "breathing/{commandId}"
    const val FOCUS_MODE = "focus/{commandId}"
    const val RECOVERY_MODE = "recovery/{commandId}"

    fun breathing(commandId: String) = "breathing/$commandId"
    fun focusMode(commandId: String) = "focus/$commandId"
    fun recoveryMode(commandId: String) = "recovery/$commandId"
}

private data class BottomTab(val route: String, val label: String, val icon: androidx.compose.ui.graphics.vector.ImageVector)

private val BOTTOM_TABS = listOf(
    BottomTab(CognitiveCloneDestinations.CONTEXT, "Today", Icons.Filled.Insights),
    BottomTab(CognitiveCloneDestinations.CHECKIN, "Check-In", Icons.Filled.CheckCircle),
    BottomTab(CognitiveCloneDestinations.INTERVENTIONS, "Restore", Icons.Filled.Notifications),
    BottomTab(CognitiveCloneDestinations.CONNECTION, "Devices", Icons.Filled.Cable),
    BottomTab(CognitiveCloneDestinations.SETTINGS, "Settings", Icons.Filled.Settings),
)

/**
 * Top-level nav graph: [CognitiveCloneDestinations.ONBOARDING] once (consent
 * + registration, built by feature-onboarding), then
 * [CognitiveCloneDestinations.MAIN] -- a bottom-nav shell hosting every
 * Module 14 screen as its own tab, plus the intervention detail screens
 * (breathing/focus/recovery) pushed on top when
 * [CognitiveCloneDestinations.INTERVENTIONS] launches one.
 *
 * "Stop/Start sensing" from the Settings tab is wired here to
 * [com.cognitiveclone.phone.service.SensingForegroundService] -- the one
 * piece of app-level wiring no feature module can own itself, since
 * feature modules don't depend on `app`.
 */
@Composable
fun CognitiveCloneNavHost(
    navController: NavHostController = rememberNavController(),
    pendingBreathingCommandId: String? = null,
    onPendingBreathingHandled: () -> Unit = {},
    onStartSensingRequested: () -> Unit = {},
    onStopSensingRequested: () -> Unit = {},
) {
    LaunchedEffect(pendingBreathingCommandId) {
        val commandId = pendingBreathingCommandId ?: return@LaunchedEffect
        if (navController.currentBackStackEntry?.destination?.route != CognitiveCloneDestinations.MAIN) {
            navController.navigate(CognitiveCloneDestinations.MAIN) {
                launchSingleTop = true
            }
        }
        navController.navigate(CognitiveCloneDestinations.breathing(commandId)) {
            launchSingleTop = true
        }
        onPendingBreathingHandled()
    }

    NavHost(navController = navController, startDestination = CognitiveCloneDestinations.ONBOARDING) {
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
            MainScaffold(
                rootNavController = navController,
                onStartSensingRequested = onStartSensingRequested,
                onStopSensingRequested = onStopSensingRequested,
            )
        }

        composable(
            CognitiveCloneDestinations.BREATHING,
            arguments = listOf(navArgument("commandId") { }),
        ) { backStackEntry ->
            val commandId = backStackEntry.arguments?.getString("commandId").orEmpty()
            BreathingScreen(commandId = commandId, onDone = { navController.popBackStack() })
        }

        composable(
            CognitiveCloneDestinations.FOCUS_MODE,
            arguments = listOf(navArgument("commandId") { }),
        ) { backStackEntry ->
            val commandId = backStackEntry.arguments?.getString("commandId").orEmpty()
            FocusModeScreen(commandId = commandId, onDone = { navController.popBackStack() })
        }

        composable(
            CognitiveCloneDestinations.RECOVERY_MODE,
            arguments = listOf(navArgument("commandId") { }),
        ) { backStackEntry ->
            val commandId = backStackEntry.arguments?.getString("commandId").orEmpty()
            RecoveryModeScreen(commandId = commandId, onDone = { navController.popBackStack() })
        }
    }
}

/** The bottom-nav shell for [CognitiveCloneDestinations.MAIN] -- five calm, user-facing destinations. */
@Composable
private fun MainScaffold(
    rootNavController: NavHostController,
    onStartSensingRequested: () -> Unit,
    onStopSensingRequested: () -> Unit,
) {
    val tabNavController = rememberNavController()

    Scaffold(
        bottomBar = {
            val backStackEntry by tabNavController.currentBackStackEntryAsState()
            val currentRoute = backStackEntry?.destination?.route
            NavigationBar(
                containerColor = MaterialTheme.colorScheme.primary,
                contentColor = MaterialTheme.colorScheme.onPrimary,
            ) {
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
                            selectedIconColor = MaterialTheme.colorScheme.onSecondaryContainer,
                            selectedTextColor = MaterialTheme.colorScheme.onPrimary,
                            indicatorColor = MaterialTheme.colorScheme.secondaryContainer,
                            unselectedIconColor = MaterialTheme.colorScheme.onPrimary.copy(alpha = 0.66f),
                            unselectedTextColor = MaterialTheme.colorScheme.onPrimary.copy(alpha = 0.66f),
                        ),
                    )
                }
            }
        },
    ) { paddingValues ->
        NavHost(
            navController = tabNavController,
            startDestination = CognitiveCloneDestinations.CONTEXT,
            modifier = Modifier.padding(paddingValues),
        ) {
            composable(CognitiveCloneDestinations.CONNECTION) { ConnectionScreen() }
            composable(CognitiveCloneDestinations.PERMISSIONS) { PermissionsScreen() }
            composable(CognitiveCloneDestinations.CONTEXT) { LiveContextScreen() }
            composable(CognitiveCloneDestinations.CHECKIN) { CheckInScreen() }
            composable(CognitiveCloneDestinations.INTERVENTIONS) {
                InterventionsListScreen(
                    onStartBreathing = { commandId ->
                        rootNavController.navigate(CognitiveCloneDestinations.breathing(commandId))
                    },
                )
            }
            composable(CognitiveCloneDestinations.DIAGNOSTICS) { DiagnosticsScreen() }
            composable(CognitiveCloneDestinations.SETTINGS) {
                SettingsScreen(
                    onStartSensingRequested = onStartSensingRequested,
                    onStopSensingRequested = onStopSensingRequested,
                    onOpenPermissions = { tabNavController.navigate(CognitiveCloneDestinations.PERMISSIONS) },
                    onOpenDiagnostics = { tabNavController.navigate(CognitiveCloneDestinations.DIAGNOSTICS) },
                )
            }
        }
    }
}
