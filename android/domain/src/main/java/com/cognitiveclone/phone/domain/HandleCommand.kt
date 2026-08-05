package com.cognitiveclone.phone.domain

import com.cognitiveclone.phone.core.common.AppError
import com.cognitiveclone.phone.core.common.AppResult
import com.cognitiveclone.phone.core.database.InterventionRecordDao
import com.cognitiveclone.phone.core.database.InterventionRecordEntity
import com.cognitiveclone.phone.core.model.domain.FeatureWindow
import com.cognitiveclone.phone.core.model.protocol.CommandAckFrame
import com.cognitiveclone.phone.core.model.protocol.CommandAckStatus
import com.cognitiveclone.phone.core.model.protocol.CommandFrame
import com.cognitiveclone.phone.data.ConnectionRepository
import com.cognitiveclone.phone.data.SessionFeatureAggregatorHolder
import javax.inject.Inject

/**
 * Reacts to a server-pushed `command` frame: records it in local history
 * (diagnostics screen, Module 13) and the live feature aggregator's
 * intervention-outcome tracking (Module 10's recovery-response/completion-
 * rate scores), then acknowledges ACCEPTED so the server's pending-command
 * tracking doesn't hang. This only covers the accept step -- per-commandType
 * behavior (the breathing screen, focus mode, etc.) belongs to
 * feature-intervention, which calls [CompleteIntervention] once the user
 * has actually gone through it.
 */
class HandleCommand @Inject constructor(
    private val connectionRepository: ConnectionRepository,
    private val interventionRecordDao: InterventionRecordDao,
    private val sessionFeatureAggregatorHolder: SessionFeatureAggregatorHolder,
) {
    suspend operator fun invoke(command: CommandFrame): AppResult<Unit> {
        val now = System.currentTimeMillis()
        interventionRecordDao.insert(
            InterventionRecordEntity(
                interventionId = command.commandId,
                commandType = command.commandType.name,
                receivedAtEpochMs = now,
                status = CommandAckStatus.ACCEPTED.name,
            ),
        )

        val aggregator = sessionFeatureAggregatorHolder.current()
        val precedingScore = aggregator?.computeScores(now, FeatureWindow.FIVE_MINUTES)?.interruptionScore
        aggregator?.recordInterventionStarted(now, precedingScore ?: 0.0)

        val ack = CommandAckFrame(
            commandId = command.commandId,
            status = CommandAckStatus.ACCEPTED,
            detail = "acknowledged; per-commandType handling in feature-intervention",
        )
        return if (connectionRepository.sendCommandAck(ack)) {
            AppResult.success(Unit)
        } else {
            AppResult.failure(AppError.Network("Failed to send command_ack for ${command.commandId}"))
        }
    }
}
