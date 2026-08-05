package com.cognitiveclone.phone.feature.connection

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognitiveclone.phone.core.model.domain.ConnectionState
import com.cognitiveclone.phone.core.network.ConnectionProfile
import com.cognitiveclone.phone.core.network.ConnectionProfileStore
import com.cognitiveclone.phone.data.ConnectionRepository
import com.cognitiveclone.phone.domain.RegisterDevice
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import javax.inject.Inject

/**
 * View model for the full connection screen (Module 1): surfaces live
 * [ConnectionState] plus the configured [ConnectionProfile] (the laptop
 * endpoint this device is set up to reach), and drives both the initial
 * connect and manual reconnect flows via [RegisterDevice].
 */
@HiltViewModel
class ConnectionViewModel @Inject constructor(
    private val connectionRepository: ConnectionRepository,
    private val registerDevice: RegisterDevice,
    connectionProfileStore: ConnectionProfileStore,
    @ApplicationContext private val context: Context,
) : ViewModel() {

    val state: StateFlow<ConnectionState> = connectionRepository.state

    /** The configured laptop endpoint (host/port/mode) this device connects to. */
    val profile: StateFlow<ConnectionProfile> = connectionProfileStore.profile.stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = ConnectionProfile(),
    )

    fun connect(appVersion: String) {
        viewModelScope.launch {
            registerDevice(appVersion)
        }
    }

    /**
     * Manual "Reconnect" action: tears down any existing session, then opens
     * a fresh one via [RegisterDevice] -- reusing the same entry point
     * [connect] uses for the initial connection.
     */
    fun reconnect() {
        viewModelScope.launch {
            connectionRepository.disconnect()
            registerDevice(appVersion())
        }
    }

    private fun appVersion(): String = try {
        @Suppress("DEPRECATION")
        context.packageManager.getPackageInfo(context.packageName, 0).versionName ?: "unknown"
    } catch (e: Exception) {
        "unknown"
    }
}
