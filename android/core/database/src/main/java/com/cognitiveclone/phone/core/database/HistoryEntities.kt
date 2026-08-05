package com.cognitiveclone.phone.core.database

import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query

/**
 * Local history of check-in submissions (`checkin.submitted` events).
 * Full check-in UI/flow is a later pass (feature-checkin, out of scope for
 * this foundation pass) — this schema exists now so `core/database` is the
 * single source of truth for local persistence going forward.
 */
@Entity(tableName = "checkin_records")
data class CheckInRecordEntity(
    @PrimaryKey val checkInId: String,
    val submittedAtEpochMs: Long,
    val moodScore: Int? = null,
    val extraJson: String? = null,
    val synced: Boolean = false,
)

@Dao
interface CheckInRecordDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(entity: CheckInRecordEntity)

    @Query("SELECT * FROM checkin_records ORDER BY submittedAtEpochMs DESC")
    suspend fun all(): List<CheckInRecordEntity>

    @Query("SELECT * FROM checkin_records WHERE synced = 0")
    suspend fun unsynced(): List<CheckInRecordEntity>

    @Query("UPDATE checkin_records SET synced = 1 WHERE checkInId = :checkInId")
    suspend fun markSynced(checkInId: String)
}

/**
 * Local history of server-pushed interventions (`command` frames whose
 * commandType is one of the intervention commands) and their delivered/acked
 * lifecycle. Full intervention UI is a later pass (feature-intervention).
 */
@Entity(tableName = "intervention_records")
data class InterventionRecordEntity(
    @PrimaryKey val interventionId: String,
    val commandType: String,
    val receivedAtEpochMs: Long,
    val status: String,
    val completedAtEpochMs: Long? = null,
)

@Dao
interface InterventionRecordDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(entity: InterventionRecordEntity)

    @Query("UPDATE intervention_records SET status = :status, completedAtEpochMs = :completedAtEpochMs WHERE interventionId = :interventionId")
    suspend fun updateStatus(interventionId: String, status: String, completedAtEpochMs: Long?)

    @Query("SELECT * FROM intervention_records ORDER BY receivedAtEpochMs DESC")
    suspend fun all(): List<InterventionRecordEntity>
}
