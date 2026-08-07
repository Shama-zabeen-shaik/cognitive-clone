package com.cognitiveclone.phone.feature.intervention

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognitiveclone.phone.core.model.protocol.CommandAckStatus
import com.cognitiveclone.phone.domain.CompleteIntervention
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class SimpleInterventionUiState(val isDone: Boolean = false)

/**
 * Shared view model for the two "out of scope for full detail" intervention
 * placeholder screens (`START_FOCUS_MODE`/`START_RECOVERY_MODE`) -- a
 * description plus Cancel/Complete, both calling
 * [CompleteIntervention][com.cognitiveclone.phone.domain.CompleteIntervention].
 * These are explicitly *not* an OS-level feature (see
 * `SimpleInterventionScreen`'s doc comment) -- this view model just tracks
 * which `commandId` is active and forwards the terminal ack.
 */
@HiltViewModel
class SimpleInterventionViewModel @Inject constructor(
    private val completeIntervention: CompleteIntervention,
) : ViewModel() {

    private val _uiState = MutableStateFlow(SimpleInterventionUiState())
    val uiState: StateFlow<SimpleInterventionUiState> = _uiState.asStateFlow()

    private var activeCommandId: String? = null

    /** Idempotent per commandId -- see [BreathingViewModel.start] for why. */
    fun start(commandId: String) {
        if (activeCommandId == commandId) return
        activeCommandId = commandId
        if (!commandId.isLocalAction()) {
            viewModelScope.launch { completeIntervention(commandId, CommandAckStatus.STARTED) }
        }
    }

    fun complete() = finish(CommandAckStatus.COMPLETED)

    fun cancel() = finish(CommandAckStatus.CANCELLED)

    private fun finish(status: CommandAckStatus) {
        val commandId = activeCommandId ?: return
        if (!commandId.isLocalAction()) {
            viewModelScope.launch { completeIntervention(commandId, status) }
        }
        _uiState.update { it.copy(isDone = true) }
    }
}

private fun String.isLocalAction(): Boolean = startsWith("local-")
