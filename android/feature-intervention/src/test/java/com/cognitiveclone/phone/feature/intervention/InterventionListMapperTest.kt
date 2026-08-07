package com.cognitiveclone.phone.feature.intervention

import com.cognitiveclone.phone.core.database.InterventionRecordEntity
import com.cognitiveclone.phone.core.model.protocol.CommandAckStatus
import com.cognitiveclone.phone.core.model.protocol.CommandType
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class InterventionListMapperTest {

    private fun record(
        id: String,
        commandType: CommandType,
        receivedAtEpochMs: Long,
        status: CommandAckStatus,
    ) = InterventionRecordEntity(
        interventionId = id,
        commandType = commandType.name,
        receivedAtEpochMs = receivedAtEpochMs,
        status = status.name,
    )

    @Test
    fun `sorts most recent first regardless of input order`() {
        val entities = listOf(
            record("old", CommandType.PING, 100L, CommandAckStatus.ACCEPTED),
            record("new", CommandType.PING, 300L, CommandAckStatus.ACCEPTED),
            record("mid", CommandType.PING, 200L, CommandAckStatus.ACCEPTED),
        )

        val result = InterventionListMapper.toUiModels(entities)

        assertEquals(listOf("new", "mid", "old"), result.map { it.interventionId })
    }

    @Test
    fun `shows start breathing action for the most recent actionable START_BREATHING record`() {
        val entities = listOf(
            record("older", CommandType.START_BREATHING, 100L, CommandAckStatus.ACCEPTED),
            record("latest", CommandType.START_BREATHING, 200L, CommandAckStatus.STARTED),
        )

        val result = InterventionListMapper.toUiModels(entities)

        assertTrue(result.first { it.interventionId == "latest" }.showStartBreathingAction)
        assertFalse(result.first { it.interventionId == "older" }.showStartBreathingAction)
    }

    @Test
    fun `does not show start breathing action when the most recent breathing record is terminal`() {
        val entities = listOf(
            record("done", CommandType.START_BREATHING, 200L, CommandAckStatus.COMPLETED),
        )

        val result = InterventionListMapper.toUiModels(entities)

        assertFalse(result.single().showStartBreathingAction)
    }

    @Test
    fun `does not show start breathing action when the most recent record is a different command type`() {
        val entities = listOf(
            record("nudge", CommandType.SHOW_NUDGE, 300L, CommandAckStatus.ACCEPTED),
            record("breathing", CommandType.START_BREATHING, 100L, CommandAckStatus.STARTED),
        )

        val result = InterventionListMapper.toUiModels(entities)

        assertFalse(result.first { it.interventionId == "nudge" }.showStartBreathingAction)
        // Not most-recent even though actionable -- the action only ever surfaces on the top row.
        assertFalse(result.first { it.interventionId == "breathing" }.showStartBreathingAction)
    }

    @Test
    fun `shows recovery action for latest actionable recovery command`() {
        val entities = listOf(
            record("recovery", CommandType.START_RECOVERY_MODE, 300L, CommandAckStatus.ACCEPTED),
        )

        val result = InterventionListMapper.toUiModels(entities)

        assertTrue(result.single().showStartRecoveryAction)
        assertFalse(result.single().showStartBreathingAction)
    }

    @Test
    fun `maps status to its display label`() {
        val entities = listOf(record("id", CommandType.START_FOCUS_MODE, 1L, CommandAckStatus.COMPLETED))

        val result = InterventionListMapper.toUiModels(entities)

        assertEquals("Completed", result.single().statusLabel)
    }

    @Test
    fun `empty input yields empty output`() {
        assertTrue(InterventionListMapper.toUiModels(emptyList()).isEmpty())
    }
}
