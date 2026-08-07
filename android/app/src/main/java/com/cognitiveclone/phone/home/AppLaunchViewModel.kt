package com.cognitiveclone.phone.home

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognitiveclone.phone.core.network.ConnectionProfileStore
import com.cognitiveclone.phone.domain.RegisterDevice
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import javax.inject.Inject

enum class LaunchDestination { CHECKING, ONBOARDING, MAIN }

@HiltViewModel
class AppLaunchViewModel @Inject constructor(
    private val profileStore: ConnectionProfileStore,
    private val registerDevice: RegisterDevice,
    @ApplicationContext private val context: Context,
) : ViewModel() {
    private val _destination = MutableStateFlow(LaunchDestination.CHECKING)
    val destination: StateFlow<LaunchDestination> = _destination.asStateFlow()

    init {
        viewModelScope.launch {
            if (profileStore.deviceId.first() == null) {
                _destination.value = LaunchDestination.ONBOARDING
            } else {
                _destination.value = LaunchDestination.MAIN
                // Reconnect quietly on every later launch. Failure remains visible
                // as an offline state on Home instead of forcing onboarding again.
                registerDevice(appVersion())
            }
        }
    }

    private fun appVersion(): String = runCatching {
        @Suppress("DEPRECATION")
        context.packageManager.getPackageInfo(context.packageName, 0).versionName ?: "unknown"
    }.getOrDefault("unknown")
}
