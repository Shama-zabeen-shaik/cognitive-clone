package com.cognitiveclone.phone.core.database

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

enum class EnqueueResult {
    INSERTED,
    DUPLICATE,
}

/**
 * DAO for the offline event queue. Implemented as an `abstract class` (not
 * an `interface`) so [enqueue] can compose the individual Room queries into
 * one real, unit-tested unit of business logic: dedup-by-primary-key plus a
 * bounded queue that evicts (marks DEAD_LETTER, never silently deletes) the
 * oldest still-active row rather than growing forever.
 */
@Dao
abstract class QueuedEventDao {

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    protected abstract suspend fun insertInternal(entity: QueuedEventEntity): Long

    @Query("SELECT COUNT(*) FROM queued_events WHERE status IN ('PENDING', 'SENT')")
    abstract suspend fun activeCount(): Int

    @Query("SELECT COUNT(*) FROM queued_events")
    abstract suspend fun totalCount(): Int

    @Query("SELECT eventId FROM queued_events WHERE status IN ('PENDING', 'SENT') ORDER BY sequenceNumber ASC LIMIT 1")
    abstract suspend fun oldestActiveEventId(): String?

    @Query("SELECT * FROM queued_events WHERE eventId = :eventId LIMIT 1")
    abstract suspend fun findById(eventId: String): QueuedEventEntity?

    @Query("SELECT * FROM queued_events WHERE status = :status ORDER BY sequenceNumber ASC LIMIT :limit")
    abstract suspend fun nextBatch(status: QueuedEventStatus = QueuedEventStatus.PENDING, limit: Int = 50): List<QueuedEventEntity>

    @Query("SELECT * FROM queued_events WHERE status IN ('PENDING', 'SENT') AND sequenceNumber > :afterSequenceNumber ORDER BY sequenceNumber ASC LIMIT :limit")
    abstract suspend fun nextReplayBatch(afterSequenceNumber: Long = -1L, limit: Int = 50): List<QueuedEventEntity>

    @Query("UPDATE queued_events SET status = :status WHERE eventId = :eventId")
    abstract suspend fun updateStatus(eventId: String, status: QueuedEventStatus)

    /**
     * Monotonic transition for a successful socket write. A fast server ACK
     * can arrive before the sending coroutine resumes; in that case the row
     * is already ACKED and must never be moved backwards to SENT.
     */
    @Query("UPDATE queued_events SET status = 'SENT' WHERE eventId = :eventId AND status = 'PENDING'")
    abstract suspend fun markSentIfPending(eventId: String)

    @Query("UPDATE queued_events SET status = 'ACKED' WHERE eventId = :eventId")
    abstract suspend fun markAcked(eventId: String)

    @Query("UPDATE queued_events SET retryCount = retryCount + 1 WHERE eventId = :eventId")
    protected abstract suspend fun incrementRetryCount(eventId: String)

    @Query("UPDATE queued_events SET status = 'DEAD_LETTER' WHERE eventId = :eventId")
    abstract suspend fun markDeadLetter(eventId: String)

    @Query("DELETE FROM queued_events WHERE status = 'ACKED' AND createdAt < :olderThanEpochMs")
    abstract suspend fun deleteAckedOlderThan(olderThanEpochMs: Long)

    @Query("DELETE FROM queued_events WHERE status = 'DEAD_LETTER' AND createdAt < :olderThanEpochMs")
    abstract suspend fun deleteDeadLetterOlderThan(olderThanEpochMs: Long)

    @Query("SELECT * FROM queued_events ORDER BY sequenceNumber ASC")
    abstract suspend fun all(): List<QueuedEventEntity>

    /**
     * Deletes every row in the queue (Diagnostics screen's "Clear queue"
     * control / Module 12's data-management operations). Unlike
     * [deleteAckedOlderThan]/[deleteDeadLetterOlderThan] this is an
     * unconditional wipe -- callers are expected to gate it behind a
     * confirmation dialog since it discards PENDING/SENT rows too.
     */
    @Query("DELETE FROM queued_events")
    abstract suspend fun clearAll()

    /**
     * Enqueue [entity], deduplicating on [QueuedEventEntity.eventId] and
     * enforcing [MAX_QUEUE_SIZE] active (PENDING/SENT) rows. When the queue
     * is full, the single oldest active row (by sequenceNumber) is marked
     * [QueuedEventStatus.DEAD_LETTER] — it is never deleted or dropped
     * without a durable status change — before the new row is admitted.
     */
    suspend fun enqueue(entity: QueuedEventEntity, maxQueueSize: Int = MAX_QUEUE_SIZE): EnqueueResult {
        if (findById(entity.eventId) != null) return EnqueueResult.DUPLICATE
        if (activeCount() >= maxQueueSize) {
            oldestActiveEventId()?.let { updateStatus(it, QueuedEventStatus.DEAD_LETTER) }
        }
        val rowId = insertInternal(entity)
        return if (rowId == -1L) EnqueueResult.DUPLICATE else EnqueueResult.INSERTED
    }

    /**
     * Increments [QueuedEventEntity.retryCount] for a send failure; once it
     * reaches [maxRetries] the row is marked [QueuedEventStatus.DEAD_LETTER]
     * instead of being retried again (never silently dropped — the row and
     * its terminal status remain queryable/exportable via diagnostics).
     */
    suspend fun markFailedIncrementRetry(eventId: String, maxRetries: Int = MAX_RETRY_COUNT) {
        incrementRetryCount(eventId)
        val entity = findById(eventId) ?: return
        if (entity.retryCount >= maxRetries) {
            markDeadLetter(eventId)
        }
    }

    companion object {
        const val MAX_QUEUE_SIZE = 5000
        const val MAX_RETRY_COUNT = 8
    }
}
