package com.cognitiveclone.phone.feature.onboarding

import androidx.lifecycle.ViewModel
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import com.cognitiveclone.phone.core.permissions.CapabilityManager
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.StateFlow
import javax.inject.Inject

/**
 * Thin wrapper over [CapabilityManager] for the permissions screen: exposes
 * its live snapshot and lets the UI trigger a re-check after the user
 * returns from a system Settings page.
 */
@HiltViewModel
class PermissionsViewModel @Inject constructor(
    private val capabilityManager: CapabilityManager,
) : ViewModel() {

    val capabilities: StateFlow<Map<String, CapabilityState>> = capabilityManager.capabilities

    fun refresh() = capabilityManager.refresh()
}
