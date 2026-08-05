package com.cognitiveclone.phone.core.permissions

import android.Manifest
import android.app.AppOpsManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.PowerManager
import android.os.Process
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import dagger.hilt.android.qualifiers.ApplicationContext
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Real, on-device implementation. Every branch below is a genuine
 * PackageManager/AppOpsManager/NotificationManagerCompat/PowerManager check
 * -- these work correctly without a physical phone (an emulator or a bare
 * Context both report accurately; permissions simply read as ungranted
 * until a user grants them). What *can't* be validated without hardware is
 * whether the underlying sensors/services actually deliver data once
 * granted -- that's [CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE],
 * which the individual sensing providers (core/sensing-*) report
 * separately once they've observed a real callback fire.
 */
@Singleton
class AndroidCapabilitySource @Inject constructor(
    @ApplicationContext private val context: Context,
) : CapabilitySource {

    override fun currentState(capabilityName: String): CapabilityState = when (capabilityName) {
        CapabilityNames.ACTIVITY_RECOGNITION -> activityRecognitionState()
        CapabilityNames.NOTIFICATION_ACCESS -> notificationAccessState()
        CapabilityNames.USAGE_ACCESS -> usageAccessState()
        CapabilityNames.LOCATION -> locationState()
        CapabilityNames.BATTERY_OPTIMIZATION_EXEMPT -> batteryOptimizationState()
        else -> CapabilityState.UNSUPPORTED
    }

    private fun activityRecognitionState(): CapabilityState {
        // ACTIVITY_RECOGNITION only became a runtime permission on API 29 (Q);
        // below that the API is available without a runtime grant.
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) return CapabilityState.OPERATIONAL
        return if (granted(Manifest.permission.ACTIVITY_RECOGNITION)) {
            CapabilityState.OPERATIONAL
        } else {
            CapabilityState.PERMISSION_DENIED
        }
    }

    private fun notificationAccessState(): CapabilityState {
        val enabled = NotificationManagerCompat.getEnabledListenerPackages(context)
        return if (context.packageName in enabled) CapabilityState.OPERATIONAL else CapabilityState.PERMISSION_DENIED
    }

    private fun usageAccessState(): CapabilityState {
        val appOps = context.getSystemService(Context.APP_OPS_SERVICE) as AppOpsManager
        val mode = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            appOps.unsafeCheckOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), context.packageName)
        } else {
            @Suppress("DEPRECATION")
            appOps.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), context.packageName)
        }
        return if (mode == AppOpsManager.MODE_ALLOWED) CapabilityState.OPERATIONAL else CapabilityState.PERMISSION_DENIED
    }

    private fun locationState(): CapabilityState {
        val hasAccess = granted(Manifest.permission.ACCESS_FINE_LOCATION) || granted(Manifest.permission.ACCESS_COARSE_LOCATION)
        return if (hasAccess) CapabilityState.OPERATIONAL else CapabilityState.PERMISSION_DENIED
    }

    private fun batteryOptimizationState(): CapabilityState {
        val powerManager = context.getSystemService(Context.POWER_SERVICE) as PowerManager
        return if (powerManager.isIgnoringBatteryOptimizations(context.packageName)) {
            CapabilityState.OPERATIONAL
        } else {
            CapabilityState.DISABLED
        }
    }

    private fun granted(permission: String): Boolean =
        ContextCompat.checkSelfPermission(context, permission) == PackageManager.PERMISSION_GRANTED
}
