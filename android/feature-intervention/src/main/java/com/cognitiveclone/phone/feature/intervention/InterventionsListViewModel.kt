package com.cognitiveclone.phone.feature.intervention

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognitiveclone.phone.core.database.InterventionRecordDao
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import javax.inject.Inject

/** Drives the Interventions list screen from [InterventionRecordDao.observeAll]'s live query. */
@HiltViewModel
class InterventionsListViewModel @Inject constructor(
    interventionRecordDao: InterventionRecordDao,
) : ViewModel() {

    val items: StateFlow<List<InterventionListItemUiModel>> = interventionRecordDao.observeAll()
        .map { InterventionListMapper.toUiModels(it) }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(STOP_TIMEOUT_MS),
            initialValue = emptyList(),
        )

    private companion object {
        const val STOP_TIMEOUT_MS = 5_000L
    }
}
