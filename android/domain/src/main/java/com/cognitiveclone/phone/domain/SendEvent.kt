package com.cognitiveclone.phone.domain

import com.cognitiveclone.phone.core.common.AppResult
import com.cognitiveclone.phone.core.model.domain.ConnectionStatus
import com.cognitiveclone.phone.core.model.protocol.EventPayload
import com.cognitiveclone.phone.data.ConnectionRepository
import com.cognitiveclone.phone.data.EventQueueRepository
import java.time.Instant
import javax.inject.Inject

/**
 * Persists a semantic event to the offline queue (source of truth — this
 * always succeeds regardless of connectivity) and opportunistically sends
 * the oldest queued event immediately if a session is live. Full
 * queue-draining-on-reconnect/WorkManager scheduling is a later pass; the
 * queue itself is durable today (core/database) so nothing is lost either way.
 */
class SendEvent @Inject constructor(
    private val eventQueueRepository: EventQueueRepository,
    private val connectionRepository: ConnectionRepository,
) {
    suspend operator fun invoke(eventType: String, payload: EventPayload): AppResult<Unit> {
        val deviceId = connectionRepository.state.value.deviceId ?: connectionRepository.deviceId()
        eventQueueRepository.enqueue(
            deviceId = deviceId,
            eventType = eventType,
            timestamp = Instant.now().toString(),
            payload = payload.toJsonObject(),
        )
        connectionRepository.refreshQueueSize()
        trySendOldestQueuedEvent()
        return AppResult.success(Unit)
    }

    private suspend fun trySendOldestQueuedEvent() {
        val state = connectionRepository.state.value
        val session = state.session ?: return
        if (state.status != ConnectionStatus.CONNECTED) return

        val entity = eventQueueRepository.nextBatch(limit = 1).firstOrNull() ?: return
        val frame = eventQueueRepository.toEventFrame(entity, session.sessionId, session.sessionToken)
        if (connectionRepository.sendEventFrameNow(frame)) {
            eventQueueRepository.markSent(entity.eventId)
        }
        connectionRepository.refreshQueueSize()
    }
}
