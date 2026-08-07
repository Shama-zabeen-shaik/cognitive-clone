package com.cognitiveclone.phone.feature.intervention

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognitiveclone.phone.core.model.protocol.CommandAckStatus
import com.cognitiveclone.phone.domain.CompleteIntervention
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import javax.inject.Inject

data class BreathingUiState(
    val snapshot: BreathingCycleState.Snapshot? = null,
    val isCancelled: Boolean = false,
)

/**
 * Drives the guided breathing screen (Module 9). Ticks
 * [BreathingCycleState] against wall-clock elapsed time, calls
 * `CompleteIntervention(commandId, STARTED)` once the exercise begins, and
 * `COMPLETED`/`CANCELLED` once it ends -- see [BreathingCycleState] for the
 * (documented, tunable) phase timings and cycle count.
 */
@HiltViewModel
class BreathingViewModel @Inject constructor(
    private val completeIntervention: CompleteIntervention,
) : ViewModel() {

    private val cycleState = BreathingCycleState()

    private val _uiState = MutableStateFlow(BreathingUiState())
    val uiState: StateFlow<BreathingUiState> = _uiState.asStateFlow()

    private var activeCommandId: String? = null
    private var tickerJob: Job? = null

    /**
     * Idempotent per [commandId] -- Compose may re-invoke the
     * `LaunchedEffect` that calls this (e.g. on recomposition) without
     * meaning to restart the exercise or double-send `STARTED`.
     */
    fun start(commandId: String) {
        if (activeCommandId == commandId) return
        activeCommandId = commandId
        if (!commandId.isLocalAction()) {
            viewModelScope.launch { completeIntervention(commandId, CommandAckStatus.STARTED) }
        }

        tickerJob?.cancel()
        tickerJob = viewModelScope.launch {
            val startedAtMs = System.currentTimeMillis()
            while (isActive) {
                val snapshot = cycleState.snapshotAt(System.currentTimeMillis() - startedAtMs)
                _uiState.update { it.copy(snapshot = snapshot) }
                if (snapshot.isFinished) {
                    if (!commandId.isLocalAction()) {
                        completeIntervention(commandId, CommandAckStatus.COMPLETED)
                    }
                    break
                }
                delay(TICK_INTERVAL_MS)
            }
        }
    }

    fun cancel() {
        val commandId = activeCommandId ?: return
        tickerJob?.cancel()
        if (!commandId.isLocalAction()) {
            viewModelScope.launch { completeIntervention(commandId, CommandAckStatus.CANCELLED) }
        }
        _uiState.update { it.copy(isCancelled = true) }
    }

    private companion object {
        const val TICK_INTERVAL_MS = 50L
    }
}

private fun String.isLocalAction(): Boolean = startsWith("local-")
