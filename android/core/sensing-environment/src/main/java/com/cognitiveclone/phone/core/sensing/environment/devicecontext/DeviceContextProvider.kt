package com.cognitiveclone.phone.core.sensing.environment.devicecontext

import com.cognitiveclone.phone.core.model.domain.DeviceContextSnapshot
import kotlinx.coroutines.flow.Flow

/** Module 7. No capability gating -- every field here is either permission-free or gracefully nullable. */
interface DeviceContextProvider {
    val snapshot: Flow<DeviceContextSnapshot>
}
