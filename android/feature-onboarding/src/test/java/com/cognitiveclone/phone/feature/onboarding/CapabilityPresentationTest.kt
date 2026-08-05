package com.cognitiveclone.phone.feature.onboarding

import com.cognitiveclone.phone.core.model.domain.CapabilityNames
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CapabilityPresentationTest {

    @Test
    fun `every capability name maps to a non-empty label`() {
        CapabilityNames.ALL.forEach { name ->
            assertTrue(CapabilityPresentation.labelFor(name).isNotBlank())
        }
    }

    @Test
    fun `operational maps to GOOD treatment`() {
        assertEquals(CapabilityPresentation.Treatment.GOOD, CapabilityPresentation.treatmentFor(CapabilityState.OPERATIONAL))
    }

    @Test
    fun `permission denied and disabled both map to NEEDS_ACTION`() {
        assertEquals(
            CapabilityPresentation.Treatment.NEEDS_ACTION,
            CapabilityPresentation.treatmentFor(CapabilityState.PERMISSION_DENIED),
        )
        assertEquals(
            CapabilityPresentation.Treatment.NEEDS_ACTION,
            CapabilityPresentation.treatmentFor(CapabilityState.DISABLED),
        )
    }

    @Test
    fun `not yet validated maps to PENDING`() {
        assertEquals(
            CapabilityPresentation.Treatment.PENDING,
            CapabilityPresentation.treatmentFor(CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE),
        )
    }

    @Test
    fun `unsupported failed and temporarily unavailable each get a distinct treatment`() {
        val unsupported = CapabilityPresentation.treatmentFor(CapabilityState.UNSUPPORTED)
        val failed = CapabilityPresentation.treatmentFor(CapabilityState.FAILED)
        val temporarilyUnavailable = CapabilityPresentation.treatmentFor(CapabilityState.TEMPORARILY_UNAVAILABLE)

        assertEquals(CapabilityPresentation.Treatment.UNSUPPORTED, unsupported)
        assertEquals(CapabilityPresentation.Treatment.FAILED, failed)
        assertEquals(CapabilityPresentation.Treatment.TEMPORARILY_UNAVAILABLE, temporarilyUnavailable)

        assertNotEquals(unsupported, failed)
        assertNotEquals(failed, temporarilyUnavailable)
        assertNotEquals(unsupported, temporarilyUnavailable)
    }

    @Test
    fun `every CapabilityState value has a status label`() {
        CapabilityState.entries.forEach { state ->
            assertTrue(CapabilityPresentation.statusLabelFor(state).isNotBlank())
        }
    }
}
