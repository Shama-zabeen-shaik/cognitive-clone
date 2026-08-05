package com.cognitiveclone.phone.feature.intervention

import com.cognitiveclone.phone.core.model.protocol.CommandAckStatus

/**
 * Pure status-label/actionability helpers over
 * [InterventionRecordEntity.status][com.cognitiveclone.phone.core.database.InterventionRecordEntity],
 * which always stores a [CommandAckStatus] name -- [HandleCommand][com.cognitiveclone.phone.domain.HandleCommand]
 * writes `ACCEPTED` on receipt and [CompleteIntervention][com.cognitiveclone.phone.domain.CompleteIntervention]
 * overwrites it with the terminal status. Kept free of Compose/Android so
 * it's directly unit testable.
 */
object InterventionStatusLabel {

    private val terminalStatuses = setOf(
        CommandAckStatus.COMPLETED,
        CommandAckStatus.CANCELLED,
        CommandAckStatus.REJECTED,
        CommandAckStatus.FAILED,
        CommandAckStatus.TIMED_OUT,
    )

    /** Human-readable label for a raw [CommandAckStatus] name; unrecognized strings pass through unchanged rather than crashing the list. */
    fun forStatus(rawStatus: String): String = when (parse(rawStatus)) {
        CommandAckStatus.ACCEPTED -> "Accepted"
        CommandAckStatus.STARTED -> "In progress"
        CommandAckStatus.COMPLETED -> "Completed"
        CommandAckStatus.CANCELLED -> "Cancelled"
        CommandAckStatus.REJECTED -> "Rejected"
        CommandAckStatus.FAILED -> "Failed"
        CommandAckStatus.TIMED_OUT -> "Timed out"
        null -> rawStatus
    }

    /**
     * True for `ACCEPTED`/`STARTED` -- "STARTED-or-earlier" in the Interventions
     * list screen's spec, i.e. not yet reached a terminal
     * [CommandAckStatus]. Used to decide whether to surface the "Start"
     * breathing affordance.
     */
    fun isActionable(rawStatus: String): Boolean {
        val status = parse(rawStatus) ?: return false
        return status !in terminalStatuses
    }

    private fun parse(rawStatus: String): CommandAckStatus? =
        runCatching { CommandAckStatus.valueOf(rawStatus) }.getOrNull()
}
