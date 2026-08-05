package com.cognitiveclone.phone.core.database

import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(manifest = Config.NONE)
class CheckInRecordDaoTest {

    private lateinit var database: CognitiveCloneDatabase
    private lateinit var dao: CheckInRecordDao

    @Before
    fun setUp() {
        database = Room.inMemoryDatabaseBuilder(
            ApplicationProvider.getApplicationContext(),
            CognitiveCloneDatabase::class.java,
        ).allowMainThreadQueries().build()
        dao = database.checkInRecordDao()
    }

    @After
    fun tearDown() {
        database.close()
    }

    private fun entity(id: String, submittedAt: Long) = CheckInRecordEntity(
        checkInId = id,
        submittedAtEpochMs = submittedAt,
        focus = "HIGH",
        energy = "MEDIUM",
        overload = "LOW",
    )

    @Test
    fun `insert then all returns rows newest first`() = runTest {
        dao.insert(entity("c1", 100))
        dao.insert(entity("c2", 200))

        val rows = dao.all()
        assertEquals(listOf("c2", "c1"), rows.map { it.checkInId })
    }

    @Test
    fun `clearAll removes every row`() = runTest {
        dao.insert(entity("c1", 100))
        dao.insert(entity("c2", 200))

        dao.clearAll()

        assertEquals(emptyList<CheckInRecordEntity>(), dao.all())
    }
}

@RunWith(RobolectricTestRunner::class)
@Config(manifest = Config.NONE)
class InterventionRecordDaoTest {

    private lateinit var database: CognitiveCloneDatabase
    private lateinit var dao: InterventionRecordDao

    @Before
    fun setUp() {
        database = Room.inMemoryDatabaseBuilder(
            ApplicationProvider.getApplicationContext(),
            CognitiveCloneDatabase::class.java,
        ).allowMainThreadQueries().build()
        dao = database.interventionRecordDao()
    }

    @After
    fun tearDown() {
        database.close()
    }

    private fun entity(id: String, receivedAt: Long) = InterventionRecordEntity(
        interventionId = id,
        commandType = "suggest_break",
        receivedAtEpochMs = receivedAt,
        status = "DELIVERED",
    )

    @Test
    fun `insert then all returns rows newest first`() = runTest {
        dao.insert(entity("i1", 100))
        dao.insert(entity("i2", 200))

        val rows = dao.all()
        assertEquals(listOf("i2", "i1"), rows.map { it.interventionId })
    }

    @Test
    fun `clearAll removes every row`() = runTest {
        dao.insert(entity("i1", 100))
        dao.insert(entity("i2", 200))

        dao.clearAll()

        assertEquals(emptyList<InterventionRecordEntity>(), dao.all())
    }
}
