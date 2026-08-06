package com.cognitiveclone.phone.data

import com.cognitiveclone.phone.core.database.EnqueueResult
import com.cognitiveclone.phone.core.database.QueuedEventDao
import com.cognitiveclone.phone.core.database.QueuedEventEntity
import com.cognitiveclone.phone.core.database.QueuedEventStatus
import com.cognitiveclone.phone.core.model.protocol.EventFrame
import com.cognitiveclone.phone.core.model.protocol.ProtocolJson
import kotlinx.serialization.json.JsonObject
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Binds `core:database`'s [QueuedEventDao] and `data`'s [SequenceNumberProvider]
 * into the offline event queue the rest of the app uses: build a durable
 * [QueuedEventEntity] from a semantic event, and later turn queued rows back
 * into [EventFrame]s for `event`/`event_batch` transmission.
 */
@Singleton
class EventQueueRepository @Inject constructor(
    private val queuedEventDao: QueuedEventDao,
    private val sequenceNumberProvider: SequenceNumberProvider,
) {

    /** Persists a new event locally and assigns it the next sequence number. */
    suspend fun enqueue(deviceId: String, eventType: String, timestamp: String, payload: JsonObject): EnqueueResult {
        val sequenceNumber = sequenceNumberProvider.next()
        val entity = QueuedEventEntity(
            eventId = UUID.randomUUID().toString(),
            eventType = eventType,
            timestamp = timestamp,
            deviceId = deviceId,
            sequenceNumber = sequenceNumber,
            payloadJson = ProtocolJson.encodeToString(JsonObject.serializer(), payload),
            createdAt = System.currentTimeMillis(),
        )
        return queuedEventDao.enqueue(entity)
    }

    suspend fun nextBatch(limit: Int = DEFAULT_BATCH_SIZE): List<QueuedEventEntity> =
        queuedEventDao.nextBatch(status = QueuedEventStatus.PENDING, limit = limit)

    /** Includes SENT rows whose ACK may have been lost when reconnecting. */
    suspend fun nextReplayBatch(afterSequenceNumber: Long = -1L, limit: Int = DEFAULT_BATCH_SIZE): List<QueuedEventEntity> =
        queuedEventDao.nextReplayBatch(afterSequenceNumber = afterSequenceNumber, limit = limit)

    suspend fun markSent(eventId: String) = queuedEventDao.markSentIfPending(eventId)

    suspend fun markAcked(eventId: String) = queuedEventDao.markAcked(eventId)

    suspend fun markFailed(eventId: String) = queuedEventDao.markFailedIncrementRetry(eventId)

    suspend fun activeQueueSize(): Int = queuedEventDao.activeCount()

    /** Turns a queued row back into the wire frame, filling in the current session identity. */
    fun toEventFrame(entity: QueuedEventEntity, sessionId: String, sessionToken: String): EventFrame = EventFrame(
        eventId = entity.eventId,
        eventType = entity.eventType,
        timestamp = entity.timestamp,
        deviceId = entity.deviceId,
        sessionId = sessionId,
        sessionToken = sessionToken,
        sequenceNumber = entity.sequenceNumber,
        payload = ProtocolJson.decodeFromString(JsonObject.serializer(), entity.payloadJson),
    )

    companion object {
        const val DEFAULT_BATCH_SIZE = 50
    }
}
