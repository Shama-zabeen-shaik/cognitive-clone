package com.cognitiveclone.phone.core.permissions

import com.cognitiveclone.phone.core.model.domain.CapabilityState
import java.util.concurrent.ConcurrentHashMap

/**
 * Fully real, non-stub [CapabilitySource] backed by an in-memory map. Used
 * by [CapabilityManagerTest] and available for the app itself to inject
 * while no physical device exists to validate [AndroidCapabilitySource]'s
 * real API calls against.
 *
 * Every capability defaults to [CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE]
 * unless overridden with [setState], matching the spec's default for a
 * fresh install.
 */
class FakeCapabilitySource : CapabilitySource {

    private val states = ConcurrentHashMap<String, CapabilityState>()

    override fun currentState(capabilityName: String): CapabilityState =
        states[capabilityName] ?: CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE

    fun setState(capabilityName: String, state: CapabilityState) {
        states[capabilityName] = state
    }

    fun reset() {
        states.clear()
    }
}
