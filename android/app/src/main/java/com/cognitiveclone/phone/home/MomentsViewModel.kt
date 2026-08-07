package com.cognitiveclone.phone.home

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognitiveclone.phone.core.database.InterventionRecordDao
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import javax.inject.Inject

data class MomentUiModel(
    val id: String,
    val title: String,
    val description: String,
    val occurredAtEpochMs: Long,
    val status: String,
)

@HiltViewModel
class MomentsViewModel @Inject constructor(
    interventionRecordDao: InterventionRecordDao,
) : ViewModel() {
    val moments: StateFlow<List<MomentUiModel>> = interventionRecordDao.observeAll()
        .map { rows ->
            rows.map { row ->
                val title = when (row.commandType) {
                    "START_BREATHING" -> "A breathing pause"
                    "START_RECOVERY_MODE" -> "A recovery moment"
                    "START_FOCUS_MODE" -> "A focus reset"
                    else -> "Support from Nori"
                }
                val description = when (row.commandType) {
                    "START_BREATHING" -> "Guided breathing was offered when your combined signals suggested a pause could help."
                    "START_RECOVERY_MODE" -> "Your preferred music recovery was made available."
                    "START_FOCUS_MODE" -> "A quieter focus window was suggested."
                    else -> "A supportive action was considered from your live context."
                }
                MomentUiModel(row.interventionId, title, description, row.receivedAtEpochMs, row.status)
            }
        }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())
}
