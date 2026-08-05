package com.cognitiveclone.phone.domain

import com.cognitiveclone.phone.core.common.AppResult
import com.cognitiveclone.phone.core.model.protocol.EventPayload
import com.cognitiveclone.phone.data.CheckInRepository
import javax.inject.Inject

/**
 * Records a check-in locally and emits it as a `checkin.submitted` event.
 * Full check-in UI/flow is feature-checkin, a later pass — this is the
 * use case that flow will call into once it exists.
 */
class SubmitCheckIn @Inject constructor(
    private val checkInRepository: CheckInRepository,
    private val sendEvent: SendEvent,
) {
    suspend operator fun invoke(moodScore: Int?): AppResult<Unit> {
        checkInRepository.record(moodScore)
        val payload = EventPayload(
            signalType = "checkin_submitted",
            value = moodScore?.toDouble() ?: 0.0,
        )
        return sendEvent("checkin.submitted", payload)
    }
}
