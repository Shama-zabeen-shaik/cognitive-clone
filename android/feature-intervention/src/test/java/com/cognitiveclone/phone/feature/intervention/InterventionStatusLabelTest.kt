package com.cognitiveclone.phone.feature.intervention

import com.cognitiveclone.phone.core.model.protocol.CommandAckStatus
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class InterventionStatusLabelTest {

    @Test
    fun `forStatus labels every CommandAckStatus`() {
        assertEquals("Accepted", InterventionStatusLabel.forStatus(CommandAckStatus.ACCEPTED.name))
        assertEquals("In progress", InterventionStatusLabel.forStatus(CommandAckStatus.STARTED.name))
        assertEquals("Completed", InterventionStatusLabel.forStatus(CommandAckStatus.COMPLETED.name))
        assertEquals("Cancelled", InterventionStatusLabel.forStatus(CommandAckStatus.CANCELLED.name))
        assertEquals("Rejected", InterventionStatusLabel.forStatus(CommandAckStatus.REJECTED.name))
        assertEquals("Failed", InterventionStatusLabel.forStatus(CommandAckStatus.FAILED.name))
        assertEquals("Timed out", InterventionStatusLabel.forStatus(CommandAckStatus.TIMED_OUT.name))
    }

    @Test
    fun `forStatus passes through an unrecognized value rather than crashing`() {
        assertEquals("SOMETHING_ELSE", InterventionStatusLabel.forStatus("SOMETHING_ELSE"))
    }

    @Test
    fun `isActionable is true for ACCEPTED and STARTED`() {
        assertTrue(InterventionStatusLabel.isActionable(CommandAckStatus.ACCEPTED.name))
        assertTrue(InterventionStatusLabel.isActionable(CommandAckStatus.STARTED.name))
    }

    @Test
    fun `isActionable is false for every terminal status`() {
        assertFalse(InterventionStatusLabel.isActionable(CommandAckStatus.COMPLETED.name))
        assertFalse(InterventionStatusLabel.isActionable(CommandAckStatus.CANCELLED.name))
        assertFalse(InterventionStatusLabel.isActionable(CommandAckStatus.REJECTED.name))
        assertFalse(InterventionStatusLabel.isActionable(CommandAckStatus.FAILED.name))
        assertFalse(InterventionStatusLabel.isActionable(CommandAckStatus.TIMED_OUT.name))
    }

    @Test
    fun `isActionable is false for an unrecognized value`() {
        assertFalse(InterventionStatusLabel.isActionable("GARBAGE"))
    }
}
