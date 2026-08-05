package com.cognitiveclone.phone.core.database

import androidx.room.Entity
import androidx.room.PrimaryKey

/** Lifecycle of one queued event on its way to the server. */
enum class QueuedEventStatus {
    PENDING,
    SENT,
    ACKED,
    DEAD_LETTER,
}

/**
 * Local mirror of an `event` frame (see core/model's `EventFrame`), persisted
 * so events survive process death / offline periods and can be replayed via
 * `event_batch` on reconnect (Reliable Delivery).
 *
 * [eventId] is the primary key: re-enqueuing the same id is a no-op dedup,
 * matching the server's own `_recent_event_ids` dedup in device_channel.py.
 */
@Entity(tableName = "queued_events")
data class QueuedEventEntity(
    @PrimaryKey val eventId: String,
    val eventType: String,
    val timestamp: String,
    val deviceId: String,
    val sequenceNumber: Long,
    val payloadJson: String,
    val retryCount: Int = 0,
    val createdAt: Long,
    val status: QueuedEventStatus = QueuedEventStatus.PENDING,
)
