package com.cognitiveclone.phone.core.permissions

import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Module 13. Tracks the current [CapabilityState] of the fixed set of
 * capabilities this app cares about ([CapabilityNames.ALL]) and exposes
 * them as a single [StateFlow] snapshot the rest of the app (registration,
 * diagnostics UI) observes.
 *
 * Backed by an injected [CapabilitySource] so the real Android-API-backed
 * source and [FakeCapabilitySource] are fully interchangeable.
 */
@Singleton
class CapabilityManager @Inject constructor(
    private val capabilitySource: CapabilitySource,
) {
    private val _capabilities = MutableStateFlow(initialSnapshot())
    val capabilities: StateFlow<Map<String, CapabilityState>> = _capabilities.asStateFlow()

    /** Re-reads every tracked capability from [capabilitySource] and republishes the snapshot. */
    fun refresh() {
        _capabilities.value = initialSnapshot()
    }

    fun stateOf(capabilityName: String): CapabilityState =
        _capabilities.value[capabilityName] ?: CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE

    private fun initialSnapshot(): Map<String, CapabilityState> =
        CapabilityNames.ALL.associateWith { name -> capabilitySource.currentState(name) }
}
