package com.cognitiveclone.phone.feature.checkin

import com.cognitiveclone.phone.core.model.domain.EnergyLevel
import com.cognitiveclone.phone.core.model.domain.FocusLevel
import com.cognitiveclone.phone.core.model.domain.OverloadLevel
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Pure-state test for the one piece of real logic on the check-in screen:
 * Submit is only enabled once focus, energy, and overload are all selected
 * (and nothing is already submitting). No Compose-UI-test harness needed.
 */
class CheckInUiStateTest {

    @Test
    fun `canSubmit is false when nothing is selected`() {
        assertFalse(CheckInUiState().canSubmit)
    }

    @Test
    fun `canSubmit is false when only some dimensions are selected`() {
        assertFalse(CheckInUiState(focus = FocusLevel.HIGH).canSubmit)
        assertFalse(CheckInUiState(focus = FocusLevel.HIGH, energy = EnergyLevel.MEDIUM).canSubmit)
        assertFalse(
            CheckInUiState(focus = FocusLevel.HIGH, overload = OverloadLevel.CALM).canSubmit,
        )
    }

    @Test
    fun `canSubmit is true once all three dimensions are selected`() {
        val state = CheckInUiState(
            focus = FocusLevel.LOW,
            energy = EnergyLevel.HIGH,
            overload = OverloadLevel.MANAGEABLE,
        )
        assertTrue(state.canSubmit)
    }

    @Test
    fun `canSubmit is false while a submission is already in flight, even if fully selected`() {
        val state = CheckInUiState(
            focus = FocusLevel.LOW,
            energy = EnergyLevel.HIGH,
            overload = OverloadLevel.MANAGEABLE,
            isSubmitting = true,
        )
        assertFalse(state.canSubmit)
    }
}
