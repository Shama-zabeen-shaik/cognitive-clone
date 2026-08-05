package com.cognitiveclone.phone.feature.connection

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognitiveclone.phone.core.model.domain.ConnectionState
import com.cognitiveclone.phone.data.ConnectionRepository
import com.cognitiveclone.phone.domain.RegisterDevice
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

/**
 * Stub view model for this pass — enough for `app/` to compile and show a
 * live connection state on screen. Full connect/disconnect UI flow,
 * pairing-token entry, and profile editing land with the full
 * feature-connection Compose UI in a later pass.
 */
@HiltViewModel
class ConnectionViewModel @Inject constructor(
    connectionRepository: ConnectionRepository,
    private val registerDevice: RegisterDevice,
) : ViewModel() {

    val state: StateFlow<ConnectionState> = connectionRepository.state

    fun connect(appVersion: String) {
        viewModelScope.launch {
            registerDevice(appVersion)
        }
    }
}
