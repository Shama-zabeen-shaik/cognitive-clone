package com.cognitiveclone.phone.feature.diagnostics

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cognitiveclone.phone.core.database.CheckInRecordDao
import com.cognitiveclone.phone.core.database.CheckInRecordEntity
import com.cognitiveclone.phone.core.database.InterventionRecordDao
import com.cognitiveclone.phone.core.database.InterventionRecordEntity
import com.cognitiveclone.phone.core.database.QueuedEventDao
import com.cognitiveclone.phone.core.database.QueuedEventEntity
import com.cognitiveclone.phone.core.database.QueuedEventStatus
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import com.cognitiveclone.phone.core.model.domain.ConnectionStatus
import com.cognitiveclone.phone.core.permissions.CapabilityManager
import com.cognitiveclone.phone.data.ConnectionRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import javax.inject.Inject

/**
 * This build has no physical device to validate real sensor/queue behavior
 * against (see module-level `CLAUDE.md`/spec) -- shown verbatim next to
 * every data section rather than ever claiming "Live".
 */
const val DIAGNOSTICS_DATA_SOURCE_LABEL = "Not yet validated on physical device"

/** One-shot (suspend-read) snapshot of the three local DAOs the diagnostics screen surfaces. */
private data class DbSnapshot(
    val recentEvents: List<QueuedEventEntity> = emptyList(),
    val recentCheckIns: List<CheckInRecordEntity> = emptyList(),
    val recentInterventions: List<InterventionRecordEntity> = emptyList(),
    val activeQueueSize: Int = 0,
    val totalQueueSize: Int = 0,
)

data class DiagnosticsUiState(
    val isLoading: Boolean = true,
    val connectionStatus: ConnectionStatus = ConnectionStatus.DISCONNECTED,
    val deviceId: String? = null,
    val lastError: String? = null,
    val lastSyncAtEpochMs: Long? = null,
    val recentEvents: List<QueuedEventEntity> = emptyList(),
    val recentCheckIns: List<CheckInRecordEntity> = emptyList(),
    val recentInterventions: List<InterventionRecordEntity> = emptyList(),
    val activeQueueSize: Int = 0,
    val totalQueueSize: Int = 0,
    val maxQueueSize: Int = QueuedEventDao.MAX_QUEUE_SIZE,
    val capabilities: Map<String, CapabilityState> = emptyMap(),
    val dataSourceLabel: String = DIAGNOSTICS_DATA_SOURCE_LABEL,
) {
    /** Timestamp string of the most recent SENT/ACKED row, or null if none has gone out yet. */
    val lastAcknowledgedEventAtRaw: String?
        get() = recentEvents.firstOrNull { it.status == QueuedEventStatus.SENT || it.status == QueuedEventStatus.ACKED }?.timestamp

    val recentEventTypeCounts: Map<String, Int>
        get() = recentEvents.groupingBy { it.eventType }.eachCount()

    fun toExportInput(): DiagnosticsExportInput = DiagnosticsExportInput(
        deviceId = deviceId,
        connectionStatus = connectionStatus.name,
        lastError = lastError,
        activeQueueSize = activeQueueSize,
        totalQueueSize = totalQueueSize,
        maxQueueSize = maxQueueSize,
        lastSyncAtEpochMs = lastSyncAtEpochMs,
        lastAcknowledgedEventAtRaw = lastAcknowledgedEventAtRaw,
        capabilities = capabilities,
        recentEventTypeCounts = recentEventTypeCounts,
        recentCheckInCount = recentCheckIns.size,
        recentInterventionCount = recentInterventions.size,
        dataSourceLabel = dataSourceLabel,
    )
}

/**
 * Module 14 -- development-only diagnostics screen. Reads three local DAOs
 * directly (per spec) rather than going through a repository, since this
 * screen's entire purpose is to expose raw local state for debugging.
 */
@HiltViewModel
class DiagnosticsViewModel @Inject constructor(
    private val queuedEventDao: QueuedEventDao,
    private val checkInRecordDao: CheckInRecordDao,
    private val interventionRecordDao: InterventionRecordDao,
    private val connectionRepository: ConnectionRepository,
    private val capabilityManager: CapabilityManager,
) : ViewModel() {

    private val _dbSnapshot = MutableStateFlow(DbSnapshot())

    val state: StateFlow<DiagnosticsUiState> = combine(
        connectionRepository.state,
        capabilityManager.capabilities,
        _dbSnapshot,
    ) { connection, capabilities, db ->
        DiagnosticsUiState(
            isLoading = false,
            connectionStatus = connection.status,
            deviceId = connection.deviceId,
            lastError = connection.lastError,
            lastSyncAtEpochMs = connection.lastSyncAtEpochMs,
            recentEvents = db.recentEvents,
            recentCheckIns = db.recentCheckIns,
            recentInterventions = db.recentInterventions,
            activeQueueSize = db.activeQueueSize,
            totalQueueSize = db.totalQueueSize,
            capabilities = capabilities,
        )
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), DiagnosticsUiState())

    init {
        capabilityManager.refresh()
        refresh()
    }

    /** Re-reads all three DAOs. Call after a mutation (e.g. [clearQueue]) or on pull-to-refresh. */
    fun refresh() {
        viewModelScope.launch {
            _dbSnapshot.value = DbSnapshot(
                recentEvents = queuedEventDao.all().asReversed(),
                recentCheckIns = checkInRecordDao.all(),
                recentInterventions = interventionRecordDao.all(),
                activeQueueSize = queuedEventDao.activeCount(),
                totalQueueSize = queuedEventDao.totalCount(),
            )
        }
    }

    /** Destructive -- the screen must confirm with the user before calling this. */
    fun clearQueue() {
        viewModelScope.launch {
            queuedEventDao.clearAll()
            refresh()
        }
    }
}
