package com.cognitiveclone.phone.domain

import com.cognitiveclone.phone.core.common.AppError
import com.cognitiveclone.phone.core.common.AppResult
import com.cognitiveclone.phone.core.database.InterventionRecordDao
import com.cognitiveclone.phone.core.model.domain.FeatureWindow
import com.cognitiveclone.phone.core.model.protocol.CommandAckFrame
import com.cognitiveclone.phone.core.model.protocol.CommandAckStatus
import com.cognitiveclone.phone.data.ConnectionRepository
import com.cognitiveclone.phone.data.SessionFeatureAggregatorHolder
import javax.inject.Inject

/**
 * Called by feature-intervention once an intervention reaches a terminal
 * state on the phone (the user finished the breathing exercise, dismissed
 * a nudge, it timed out, etc.): records the outcome in local history and
 * the live feature aggregator (feeding Module 10's recovery-response /
 * intervention-completion-rate scores), then sends the terminal
 * `command_ack`.
 */
class CompleteIntervention @Inject constructor(
    private val connectionRepository: ConnectionRepository,
    private val interventionRecordDao: InterventionRecordDao,
    private val sessionFeatureAggregatorHolder: SessionFeatureAggregatorHolder,
) {
    suspend operator fun invoke(commandId: String, status: CommandAckStatus, detail: String? = null): AppResult<Unit> {
        val now = System.currentTimeMillis()
        interventionRecordDao.updateStatus(commandId, status.name, now)

        val aggregator = sessionFeatureAggregatorHolder.current()
        val followingScore = aggregator?.computeScores(now, FeatureWindow.FIVE_MINUTES)?.interruptionScore
        aggregator?.recordInterventionOutcome(now, status, followingScore)

        val ack = CommandAckFrame(commandId = commandId, status = status, detail = detail)
        return if (connectionRepository.sendCommandAck(ack)) {
            AppResult.success(Unit)
        } else {
            AppResult.failure(AppError.Network("Failed to send command_ack for $commandId"))
        }
    }
}
