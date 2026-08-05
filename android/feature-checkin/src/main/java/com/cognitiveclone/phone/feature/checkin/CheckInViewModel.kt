package com.cognitiveclone.phone.feature.checkin

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognitiveclone.phone.core.common.AppResult
import com.cognitiveclone.phone.core.model.domain.CheckInInput
import com.cognitiveclone.phone.core.model.domain.EnergyLevel
import com.cognitiveclone.phone.core.model.domain.FocusLevel
import com.cognitiveclone.phone.core.model.domain.OverloadLevel
import com.cognitiveclone.phone.domain.SubmitCheckIn
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

/**
 * UI state for the check-in screen's three single-select groups.
 * [canSubmit] is the one piece of real logic on this screen worth testing
 * without a Compose-UI-test harness: Submit is enabled only once all three
 * dimensions are chosen and nothing is already in flight.
 */
data class CheckInUiState(
    val focus: FocusLevel? = null,
    val energy: EnergyLevel? = null,
    val overload: OverloadLevel? = null,
    val isSubmitting: Boolean = false,
    val submittedMessage: String? = null,
    val errorMessage: String? = null,
) {
    val canSubmit: Boolean
        get() = focus != null && energy != null && overload != null && !isSubmitting
}

/**
 * Backs the check-in screen (Module 8). Note is intentionally never
 * populated here — [CheckInInput.note] stays `null` per the project's
 * privacy requirement; only a future Settings-gated toggle may change that.
 *
 * Rate-limiting how often the check-in prompt itself is shown (Module 8:
 * "do not repeatedly interrupt the user") is a caller/scheduling concern
 * outside this screen's scope — this ViewModel only handles a single,
 * already-presented check-in submission honestly.
 */
@HiltViewModel
class CheckInViewModel @Inject constructor(
    private val submitCheckIn: SubmitCheckIn,
) : ViewModel() {

    private val _uiState = MutableStateFlow(CheckInUiState())
    val uiState: StateFlow<CheckInUiState> = _uiState.asStateFlow()

    fun selectFocus(focus: FocusLevel) {
        _uiState.update { it.copy(focus = focus, submittedMessage = null, errorMessage = null) }
    }

    fun selectEnergy(energy: EnergyLevel) {
        _uiState.update { it.copy(energy = energy, submittedMessage = null, errorMessage = null) }
    }

    fun selectOverload(overload: OverloadLevel) {
        _uiState.update { it.copy(overload = overload, submittedMessage = null, errorMessage = null) }
    }

    fun submit() {
        val current = _uiState.value
        val focus = current.focus
        val energy = current.energy
        val overload = current.overload
        if (focus == null || energy == null || overload == null || current.isSubmitting) return

        viewModelScope.launch {
            _uiState.update { it.copy(isSubmitting = true, errorMessage = null) }
            when (val result = submitCheckIn(CheckInInput(focus = focus, energy = energy, overload = overload))) {
                is AppResult.Success -> {
                    _uiState.value = CheckInUiState(submittedMessage = "Check-in recorded.")
                }
                is AppResult.Failure -> {
                    _uiState.update { it.copy(isSubmitting = false, errorMessage = result.error.message) }
                }
            }
        }
    }

    fun dismissMessages() {
        _uiState.update { it.copy(submittedMessage = null, errorMessage = null) }
    }
}
