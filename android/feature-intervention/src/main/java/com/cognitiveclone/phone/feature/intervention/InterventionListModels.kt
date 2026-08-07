package com.cognitiveclone.phone.feature.intervention

import com.cognitiveclone.phone.core.database.InterventionRecordEntity
import com.cognitiveclone.phone.core.model.protocol.CommandType

/** One row on the Interventions list screen. */
data class InterventionListItemUiModel(
    val interventionId: String,
    val commandType: String,
    val receivedAtEpochMs: Long,
    val statusLabel: String,
    /** True only for the single most recent row when it's an actionable (not-yet-terminal) START_BREATHING command. */
    val showStartBreathingAction: Boolean,
    /** True for the latest accepted/started music recovery command. */
    val showStartRecoveryAction: Boolean,
)

/**
 * Pure mapping from DB rows to list UI models, kept separate from
 * [InterventionsListViewModel] so it's directly unit testable (see
 * `InterventionListMapperTest`).
 */
object InterventionListMapper {

    fun toUiModels(entities: List<InterventionRecordEntity>): List<InterventionListItemUiModel> {
        val sorted = entities.sortedByDescending { it.receivedAtEpochMs }
        return sorted.mapIndexed { index, entity ->
            val isMostRecent = index == 0
            InterventionListItemUiModel(
                interventionId = entity.interventionId,
                commandType = entity.commandType,
                receivedAtEpochMs = entity.receivedAtEpochMs,
                statusLabel = InterventionStatusLabel.forStatus(entity.status),
                showStartBreathingAction = isMostRecent &&
                    entity.commandType == CommandType.START_BREATHING.name &&
                    InterventionStatusLabel.isActionable(entity.status),
                showStartRecoveryAction = isMostRecent &&
                    entity.commandType == CommandType.START_RECOVERY_MODE.name &&
                    InterventionStatusLabel.isActionable(entity.status),
            )
        }
    }
}
