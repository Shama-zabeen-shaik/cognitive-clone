package com.cognitiveclone.phone.data

import com.cognitiveclone.phone.core.database.CheckInRecordDao
import com.cognitiveclone.phone.core.database.CheckInRecordEntity
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton

/** Local check-in history (full check-in UI is a later pass — feature-checkin). */
@Singleton
class CheckInRepository @Inject constructor(private val checkInRecordDao: CheckInRecordDao) {

    suspend fun record(moodScore: Int?, extraJson: String? = null): String {
        val checkInId = UUID.randomUUID().toString()
        checkInRecordDao.insert(
            CheckInRecordEntity(
                checkInId = checkInId,
                submittedAtEpochMs = System.currentTimeMillis(),
                moodScore = moodScore,
                extraJson = extraJson,
            ),
        )
        return checkInId
    }

    suspend fun history(): List<CheckInRecordEntity> = checkInRecordDao.all()
}
