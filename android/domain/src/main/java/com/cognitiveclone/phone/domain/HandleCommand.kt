package com.cognitiveclone.phone.domain

import com.cognitiveclone.phone.core.common.AppError
import com.cognitiveclone.phone.core.common.AppResult
import com.cognitiveclone.phone.core.model.protocol.CommandAckFrame
import com.cognitiveclone.phone.core.model.protocol.CommandAckStatus
import com.cognitiveclone.phone.core.model.protocol.CommandFrame
import com.cognitiveclone.phone.data.ConnectionRepository
import javax.inject.Inject

/**
 * Reacts to a server-pushed `command` frame. Full per-commandType
 * intervention behavior (SHOW_NUDGE, START_BREATHING, etc.) belongs to
 * feature-intervention, out of scope this pass — for now this
 * acknowledges receipt with ACCEPTED so the server's pending-command
 * tracking (`PhoneDeviceChannel._pending_commands`) doesn't hang waiting
 * for a client that silently ignored it.
 */
class HandleCommand @Inject constructor(
    private val connectionRepository: ConnectionRepository,
) {
    suspend operator fun invoke(command: CommandFrame): AppResult<Unit> {
        val ack = CommandAckFrame(
            commandId = command.commandId,
            status = CommandAckStatus.ACCEPTED,
            detail = "acknowledged; intervention handling lands in a later pass",
        )
        return if (connectionRepository.sendCommandAck(ack)) {
            AppResult.success(Unit)
        } else {
            AppResult.failure(AppError.Network("Failed to send command_ack for ${command.commandId}"))
        }
    }
}
