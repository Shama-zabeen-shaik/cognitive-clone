package com.cognitiveclone.phone.feature.onboarding

import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState

/**
 * Pure UI-presentation mapping for [CapabilityState] / [CapabilityNames], kept
 * separate from any Compose code so it's unit-testable without Robolectric or
 * a Compose-UI-test harness.
 */
object CapabilityPresentation {

    /** Visual treatment bucket for a [CapabilityState]. Every enum value gets its own distinct treatment. */
    enum class Treatment {
        /** Fully working — e.g. green/check styling. */
        GOOD,

        /** User can fix this right now via the row's action button. */
        NEEDS_ACTION,

        /** Neither good nor bad — hasn't been observed on a physical device yet. */
        PENDING,

        /** This capability doesn't exist on this device/API level; the action button should not be shown. */
        UNSUPPORTED,

        /** The underlying check itself failed (not simply "denied"). */
        FAILED,

        /** Transient — may resolve on its own (e.g. a system service briefly unavailable). */
        TEMPORARILY_UNAVAILABLE,
    }

    /** Human-readable name for a [CapabilityNames] constant, for the permissions list row title. */
    fun labelFor(capabilityName: String): String = when (capabilityName) {
        CapabilityNames.ACTIVITY_RECOGNITION -> "Activity Recognition"
        CapabilityNames.NOTIFICATION_ACCESS -> "Notification Access"
        CapabilityNames.USAGE_ACCESS -> "Usage Access"
        CapabilityNames.LOCATION -> "Location"
        CapabilityNames.BATTERY_OPTIMIZATION_EXEMPT -> "Battery Optimization Exemption"
        else -> capabilityName
    }

    /** Maps every [CapabilityState] value to its own [Treatment]. */
    fun treatmentFor(state: CapabilityState): Treatment = when (state) {
        CapabilityState.OPERATIONAL -> Treatment.GOOD
        CapabilityState.PERMISSION_DENIED -> Treatment.NEEDS_ACTION
        CapabilityState.DISABLED -> Treatment.NEEDS_ACTION
        CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE -> Treatment.PENDING
        CapabilityState.UNSUPPORTED -> Treatment.UNSUPPORTED
        CapabilityState.FAILED -> Treatment.FAILED
        CapabilityState.TEMPORARILY_UNAVAILABLE -> Treatment.TEMPORARILY_UNAVAILABLE
    }

    /** Human-readable status text for a [CapabilityState]. */
    fun statusLabelFor(state: CapabilityState): String = when (state) {
        CapabilityState.OPERATIONAL -> "Operational"
        CapabilityState.PERMISSION_DENIED -> "Permission denied — action needed"
        CapabilityState.DISABLED -> "Disabled — action needed"
        CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE -> "Not yet validated on this device"
        CapabilityState.UNSUPPORTED -> "Not supported on this device"
        CapabilityState.FAILED -> "Check failed"
        CapabilityState.TEMPORARILY_UNAVAILABLE -> "Temporarily unavailable"
    }
}
