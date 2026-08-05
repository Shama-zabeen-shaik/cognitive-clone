package com.cognitiveclone.phone.core.permissions

import com.cognitiveclone.phone.core.model.domain.CapabilityState

/**
 * Reads the *current* state of one named capability from wherever that
 * information actually lives (PackageManager, ActivityRecognition API,
 * NotificationListenerService enablement, etc). [CapabilityManager] polls
 * this to build the `StateFlow<Map<String, CapabilityState>>` the rest of
 * the app observes.
 *
 * Kept as an interface specifically so it can be backed by
 * [FakeCapabilitySource] in tests and (this pass) in the app itself, since
 * there is no physical device to validate the real Android APIs against
 * yet — see [AndroidCapabilitySource].
 */
interface CapabilitySource {
    fun currentState(capabilityName: String): CapabilityState
}
