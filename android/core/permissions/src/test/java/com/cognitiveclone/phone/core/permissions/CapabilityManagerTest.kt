package com.cognitiveclone.phone.core.permissions

import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test

class CapabilityManagerTest {

    private lateinit var fakeSource: FakeCapabilitySource
    private lateinit var manager: CapabilityManager

    @Before
    fun setUp() {
        fakeSource = FakeCapabilitySource()
        manager = CapabilityManager(fakeSource)
    }

    @Test
    fun `every tracked capability defaults to not_yet_validated_on_physical_device`() {
        val snapshot = manager.capabilities.value
        assertEquals(CapabilityNames.ALL.toSet(), snapshot.keys)
        CapabilityNames.ALL.forEach { name ->
            assertEquals(CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE, snapshot[name])
        }
    }

    @Test
    fun `stateOf returns the current snapshot value for a tracked capability`() {
        fakeSource.setState(CapabilityNames.NOTIFICATION_ACCESS, CapabilityState.OPERATIONAL)
        manager.refresh()
        assertEquals(CapabilityState.OPERATIONAL, manager.stateOf(CapabilityNames.NOTIFICATION_ACCESS))
    }

    @Test
    fun `refresh re-reads every capability from the source and republishes the whole snapshot`() {
        fakeSource.setState(CapabilityNames.LOCATION, CapabilityState.PERMISSION_DENIED)
        fakeSource.setState(CapabilityNames.USAGE_ACCESS, CapabilityState.DISABLED)

        manager.refresh()

        val snapshot = manager.capabilities.value
        assertEquals(CapabilityState.PERMISSION_DENIED, snapshot[CapabilityNames.LOCATION])
        assertEquals(CapabilityState.DISABLED, snapshot[CapabilityNames.USAGE_ACCESS])
        assertEquals(CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE, snapshot[CapabilityNames.ACTIVITY_RECOGNITION])
    }

    @Test
    fun `stateOf on an untracked capability name falls back to not_yet_validated`() {
        assertEquals(
            CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE,
            manager.stateOf("some_unknown_capability"),
        )
    }
}
