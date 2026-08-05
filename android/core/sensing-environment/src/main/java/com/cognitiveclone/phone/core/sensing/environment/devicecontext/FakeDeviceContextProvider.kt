package com.cognitiveclone.phone.core.sensing.environment.devicecontext

import com.cognitiveclone.phone.core.model.domain.BrightnessBucket
import com.cognitiveclone.phone.core.model.domain.DeviceContextSnapshot
import com.cognitiveclone.phone.core.model.domain.NetworkType
import com.cognitiveclone.phone.core.model.domain.OrientationState
import com.cognitiveclone.phone.core.model.domain.ThermalStatus
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

/** Scriptable, deterministic double for tests/demos -- never touches real system services. */
class FakeDeviceContextProvider(
    initial: DeviceContextSnapshot = DEFAULT_SNAPSHOT,
) : DeviceContextProvider {

    private val _snapshot = MutableStateFlow(initial)
    override val snapshot: Flow<DeviceContextSnapshot> = _snapshot.asStateFlow()

    fun emit(snapshot: DeviceContextSnapshot) {
        _snapshot.value = snapshot
    }

    companion object {
        val DEFAULT_SNAPSHOT = DeviceContextSnapshot(
            timestampEpochMs = 0L,
            batteryPercent = 100,
            isCharging = false,
            isPowerSaveMode = false,
            isHeadphonesConnected = false,
            isBluetoothAudioConnected = false,
            networkType = NetworkType.WIFI,
            isWifiEnabled = true,
            isDoNotDisturbOn = null,
            brightnessBucket = BrightnessBucket.MEDIUM,
            thermalStatus = ThermalStatus.NONE,
            orientation = OrientationState.PORTRAIT,
            timeZoneOffsetMinutes = 0,
            localTimeBucket = "morning",
        )
    }
}
