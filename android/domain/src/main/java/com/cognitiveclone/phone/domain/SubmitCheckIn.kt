package com.cognitiveclone.phone.domain

import com.cognitiveclone.phone.core.common.AppResult
import com.cognitiveclone.phone.core.model.domain.CheckInInput
import com.cognitiveclone.phone.core.model.protocol.EventPayload
import com.cognitiveclone.phone.data.CheckInRepository
import javax.inject.Inject
import kotlinx.serialization.json.JsonPrimitive

/**
 * Records a check-in locally (always, regardless of connectivity -- local
 * history is the source of truth) and emits it as a `checkin.submitted`
 * event. [CheckInInput.note] is deliberately never included in the outgoing
 * payload -- it's local-only, per Module 8's privacy requirement.
 */
class SubmitCheckIn @Inject constructor(
    private val checkInRepository: CheckInRepository,
    private val sendEvent: SendEvent,
) {
    suspend operator fun invoke(input: CheckInInput): AppResult<Unit> {
        checkInRepository.record(input)
        val payload = EventPayload(
            signalType = "checkin_submitted",
            value = 1.0,
            extras = mapOf(
                "focus" to JsonPrimitive(input.focus.name.lowercase()),
                "energy" to JsonPrimitive(input.energy.name.lowercase()),
                "overload" to JsonPrimitive(input.overload.name.lowercase()),
            ),
        )
        return sendEvent("checkin.submitted", payload)
    }
}
