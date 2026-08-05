package com.cognitiveclone.phone.core.database

import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

/**
 * Local history of check-in submissions (`checkin.submitted` events).
 * [focus]/[energy]/[overload] store [com.cognitiveclone.phone.core.model.domain.FocusLevel]
 * /[com.cognitiveclone.phone.core.model.domain.EnergyLevel]/
 * [com.cognitiveclone.phone.core.model.domain.OverloadLevel] names. [note] is
 * local-only (see [com.cognitiveclone.phone.core.model.domain.CheckInInput]'s
 * doc comment) -- never included in the outgoing event payload.
 */
@Entity(tableName = "checkin_records")
data class CheckInRecordEntity(
    @PrimaryKey val checkInId: String,
    val submittedAtEpochMs: Long,
    val focus: String,
    val energy: String,
    val overload: String,
    val note: String? = null,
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

    /** Deletes every check-in record (Module 12's "Delete-all-local-data control"). */
    @Query("DELETE FROM checkin_records")
    suspend fun clearAll()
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

    /**
     * Same rows/ordering as [all], but as a live [Flow] -- Room re-runs the
     * query and re-emits whenever `intervention_records` changes. Added for
     * `feature-intervention`'s Interventions list screen, which needs to
     * notice a newly-pushed command (e.g. `START_BREATHING`) while the
     * screen is on-screen without polling. Purely additive: [all] is
     * unchanged and still used by existing callers.
     */
    @Query("SELECT * FROM intervention_records ORDER BY receivedAtEpochMs DESC")
    fun observeAll(): Flow<List<InterventionRecordEntity>>

    /** Deletes every intervention record (Module 12's "Delete-all-local-data control"). */
    @Query("DELETE FROM intervention_records")
    suspend fun clearAll()
}
