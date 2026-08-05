package com.cognitiveclone.phone.core.model.domain

/**
 * A single named capability (e.g. "activity_recognition") and its current
 * state, as reported by [com.cognitiveclone.phone.core.model.domain] layer
 * consumers such as `CapabilityManager` and sent to the server on the
 * `register` frame.
 */
data class DeviceCapability(
    val name: String,
    val state: CapabilityState,
    val requiredUserAction: String? = null,
)

/** The fixed set of capability names this app tracks (Module 13). */
object CapabilityNames {
    const val ACTIVITY_RECOGNITION = "activity_recognition"
    const val NOTIFICATION_ACCESS = "notification_access"
    const val USAGE_ACCESS = "usage_access"
    const val LOCATION = "location"
    const val BATTERY_OPTIMIZATION_EXEMPT = "battery_optimization_exempt"

    val ALL: List<String> = listOf(
        ACTIVITY_RECOGNITION,
        NOTIFICATION_ACCESS,
        USAGE_ACCESS,
        LOCATION,
        BATTERY_OPTIMIZATION_EXEMPT,
    )
}
