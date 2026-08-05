package com.cognitiveclone.phone.core.permissions

import android.content.Context
import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import dagger.hilt.android.qualifiers.ApplicationContext
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Real, on-device implementation. There is no physical phone or emulator
 * available in this pass (see module-level docs), so every branch below is
 * a real, compiling implementation shell that defaults to
 * [CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE] with a `TODO()`-
 * documented follow-up for the real PackageManager/ActivityRecognition/
 * NotificationListenerService/LocationManager checks a later pass will
 * wire in once hardware is available. [FakeCapabilitySource] (used
 * everywhere in tests, and injectable app-wide today) is the fully real
 * counterpart that does not carry this caveat.
 */
@Singleton
class AndroidCapabilitySource @Inject constructor(
    @ApplicationContext private val context: Context,
) : CapabilitySource {

    override fun currentState(capabilityName: String): CapabilityState = when (capabilityName) {
        CapabilityNames.ACTIVITY_RECOGNITION -> notYetValidated()
        CapabilityNames.NOTIFICATION_ACCESS -> notYetValidated()
        CapabilityNames.USAGE_ACCESS -> notYetValidated()
        CapabilityNames.LOCATION -> notYetValidated()
        CapabilityNames.BATTERY_OPTIMIZATION_EXEMPT -> notYetValidated()
        else -> CapabilityState.UNSUPPORTED
    }

    private fun notYetValidated(): CapabilityState {
        // TODO(no-hardware-this-pass): replace with the real on-device check
        // once a physical phone is available:
        //  - activity_recognition: ContextCompat.checkSelfPermission(context, Manifest.permission.ACTIVITY_RECOGNITION)
        //  - notification_access: NotificationManagerCompat.getEnabledListenerPackages(context)
        //  - usage_access: AppOpsManager#checkOpNoThrow(OPSTR_GET_USAGE_STATS, ...)
        //  - location: ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION)
        //  - battery_optimization_exempt: PowerManager#isIgnoringBatteryOptimizations(packageName)
        return CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE
    }
}
