package com.cognitiveclone.phone.data

import com.cognitiveclone.phone.core.database.CheckInRecordDao
import com.cognitiveclone.phone.core.database.CheckInRecordEntity
import com.cognitiveclone.phone.core.model.domain.CheckInInput
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton

/** Local check-in history (Module 8). */
@Singleton
class CheckInRepository @Inject constructor(private val checkInRecordDao: CheckInRecordDao) {

    suspend fun record(input: CheckInInput): String {
        val checkInId = UUID.randomUUID().toString()
        checkInRecordDao.insert(
            CheckInRecordEntity(
                checkInId = checkInId,
                submittedAtEpochMs = System.currentTimeMillis(),
                focus = input.focus.name,
                energy = input.energy.name,
                overload = input.overload.name,
                note = input.note,
            ),
        )
        return checkInId
    }

    suspend fun history(): List<CheckInRecordEntity> = checkInRecordDao.all()
}
