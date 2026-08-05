package com.cognitiveclone.phone.feature.settings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognitiveclone.phone.core.database.CheckInRecordDao
import com.cognitiveclone.phone.core.database.InterventionRecordDao
import com.cognitiveclone.phone.core.database.QueuedEventDao
import com.cognitiveclone.phone.core.model.domain.ConnectionMode
import com.cognitiveclone.phone.core.network.ConnectionProfile
import com.cognitiveclone.phone.core.network.ConnectionProfileStore
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import javax.inject.Inject

/**
 * Fixed sampling cadences already baked into the sensing providers (Module
 * 14's "sampling-interval display" is informational only for this pass --
 * see [SignalSettingsStore]'s KDoc for why these aren't configurable yet).
 * Mirrors `RealActivityProvider.EMIT_INTERVAL_MS` (`core:sensing-behavior`)
 * and the ~60s cognitive-score publish cadence.
 */
object SamplingIntervals {
    const val ACTIVITY_CADENCE_SECONDS = 60
    const val SCORE_PUBLISH_INTERVAL_SECONDS = 60
}

data class SettingsUiState(
    val isLoading: Boolean = true,
    val connectionProfile: ConnectionProfile = ConnectionProfile(),
    val signalStates: Map<String, Boolean> = SignalNames.ALL.associateWith { true },
    val sensingEnabled: Boolean = true,
)

/**
 * Module 14 -- user-facing settings / privacy-controls screen. Owns
 * connection profile editing, the local [SignalSettingsStore] toggle set,
 * and the "delete all local data" control over the three history DAOs
 * extended in this pass. Does **not** own the sensing foreground service
 * itself (wrong dependency direction from a feature module into `app/`) --
 * see [SettingsScreen]'s `onStartSensingRequested`/`onStopSensingRequested`
 * callback params for how that's wired by a human later.
 */
@HiltViewModel
class SettingsViewModel @Inject constructor(
    private val connectionProfileStore: ConnectionProfileStore,
    private val signalSettingsStore: SignalSettingsStore,
    private val queuedEventDao: QueuedEventDao,
    private val checkInRecordDao: CheckInRecordDao,
    private val interventionRecordDao: InterventionRecordDao,
) : ViewModel() {

    val state: StateFlow<SettingsUiState> = combine(
        connectionProfileStore.profile,
        signalSettingsStore.signalStates,
        signalSettingsStore.sensingEnabled,
    ) { profile, signals, sensingEnabled ->
        SettingsUiState(
            isLoading = false,
            connectionProfile = profile,
            signalStates = signals,
            sensingEnabled = sensingEnabled,
        )
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), SettingsUiState())

    fun setSignalEnabled(name: String, enabled: Boolean) {
        viewModelScope.launch { signalSettingsStore.setSignalEnabled(name, enabled) }
    }

    fun updateHost(host: String) {
        viewModelScope.launch { connectionProfileStore.updateHost(host) }
    }

    /**
     * Validates [portText] via [parseValidPort] before persisting anything.
     * Returns `true` if it was valid and applied, `false` if rejected -- the
     * screen shows a validation error on `false` and does not call this
     * again until the user edits the field.
     */
    fun updatePort(portText: String): Boolean {
        val port = parseValidPort(portText) ?: return false
        viewModelScope.launch { connectionProfileStore.updatePort(port) }
        return true
    }

    fun updateMode(mode: ConnectionMode) {
        viewModelScope.launch { connectionProfileStore.updateMode(mode) }
    }

    /**
     * Persists the "should be sensing" flag this screen displays. Does not
     * itself start/stop [com.cognitiveclone.phone.service.SensingForegroundService]
     * -- the screen also invokes the `onStartSensingRequested`/
     * `onStopSensingRequested` callback for that, since a feature module
     * cannot reference `app/`.
     */
    fun setSensingEnabled(enabled: Boolean) {
        viewModelScope.launch { signalSettingsStore.setSensingEnabled(enabled) }
    }

    /** Module 12's "Delete all local data" control. Screen must confirm with the user before calling this -- it is irreversible. */
    fun deleteAllLocalData() {
        viewModelScope.launch {
            queuedEventDao.clearAll()
            checkInRecordDao.clearAll()
            interventionRecordDao.clearAll()
        }
    }
}
