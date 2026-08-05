package com.cognitiveclone.phone.core.database

import androidx.room.Database
import androidx.room.RoomDatabase
import androidx.room.TypeConverter
import androidx.room.TypeConverters

class QueuedEventStatusConverter {
    @TypeConverter
    fun fromStatus(status: QueuedEventStatus): String = status.name

    @TypeConverter
    fun toStatus(value: String): QueuedEventStatus = QueuedEventStatus.valueOf(value)
}

@Database(
    entities = [
        QueuedEventEntity::class,
        CheckInRecordEntity::class,
        InterventionRecordEntity::class,
    ],
    version = 1,
    exportSchema = true,
)
@TypeConverters(QueuedEventStatusConverter::class)
abstract class CognitiveCloneDatabase : RoomDatabase() {
    abstract fun queuedEventDao(): QueuedEventDao
    abstract fun checkInRecordDao(): CheckInRecordDao
    abstract fun interventionRecordDao(): InterventionRecordDao

    companion object {
        const val DATABASE_NAME = "cognitive_clone.db"
    }
}
