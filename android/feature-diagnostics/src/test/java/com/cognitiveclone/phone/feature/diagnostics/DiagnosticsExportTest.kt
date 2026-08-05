package com.cognitiveclone.phone.feature.diagnostics

import com.cognitiveclone.phone.core.database.QueuedEventEntity
import com.cognitiveclone.phone.core.database.QueuedEventStatus
import com.cognitiveclone.phone.core.model.domain.CapabilityState
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Privacy-relevant test: [buildDiagnosticsExportText] must never leak a raw
 * event payload value into the exported (share-sheet-bound) text, even when
 * the underlying [QueuedEventEntity.payloadJson] contains something that
 * looks sensitive.
 */
class DiagnosticsExportTest {

    private val sensitivePayload =
        """{"signal_type":"notification_load","value":0.4,"notification_text":"secret message from mom"}"""

    private fun sensitiveEvent(id: String = "e1", eventType: String = "context.notification_load") = QueuedEventEntity(
        eventId = id,
        eventType = eventType,
        timestamp = "2026-01-01T00:00:00Z",
        deviceId = "device-1",
        sequenceNumber = 1,
        payloadJson = sensitivePayload,
        createdAt = 1L,
        status = QueuedEventStatus.SENT,
    )

    @Test
    fun `export never leaks a raw payload value even from a sensitive-looking fixture`() {
        val state = DiagnosticsUiState(
            recentEvents = listOf(sensitiveEvent()),
            capabilities = mapOf("activity_recognition" to CapabilityState.OPERATIONAL),
        )

        val text = buildDiagnosticsExportText(state.toExportInput(), nowEpochMs = 1000L)

        assertFalse(text.contains("secret message from mom"))
        assertFalse(text.contains("notification_text"))
        assertFalse(text.contains(sensitivePayload))
        assertTrue(text.contains("context.notification_load: 1"))
    }

    @Test
    fun `export includes device id, queue counts, and capability states`() {
        val state = DiagnosticsUiState(
            deviceId = "device-42",
            activeQueueSize = 3,
            totalQueueSize = 10,
            maxQueueSize = 5000,
            capabilities = mapOf("location" to CapabilityState.PERMISSION_DENIED),
        )

        val text = buildDiagnosticsExportText(state.toExportInput(), nowEpochMs = 1000L)

        assertTrue(text.contains("device-42"))
        assertTrue(text.contains("Active: 3 / 5000"))
        assertTrue(text.contains("Total (incl. acked/dead-letter): 10"))
        assertTrue(text.contains("location: PERMISSION_DENIED"))
    }

    @Test
    fun `data source label always states not yet validated on physical device`() {
        val text = buildDiagnosticsExportText(DiagnosticsUiState().toExportInput(), nowEpochMs = 1000L)
        assertTrue(text.contains(DIAGNOSTICS_DATA_SOURCE_LABEL))
    }

    @Test
    fun `recentEventTypeCounts aggregates by eventType across multiple events`() {
        val state = DiagnosticsUiState(
            recentEvents = listOf(
                sensitiveEvent("e1", "context.notification_load"),
                sensitiveEvent("e2", "context.notification_load"),
                sensitiveEvent("e3", "behavior.activity_change"),
            ),
        )

        assertEquals(
            mapOf("context.notification_load" to 2, "behavior.activity_change" to 1),
            state.recentEventTypeCounts,
        )
    }

    @Test
    fun `lastAcknowledgedEventAtRaw picks the most recent SENT or ACKED row`() {
        val state = DiagnosticsUiState(
            recentEvents = listOf(
                sensitiveEvent("e1").copy(timestamp = "2026-01-01T00:02:00Z", status = QueuedEventStatus.PENDING),
                sensitiveEvent("e2").copy(timestamp = "2026-01-01T00:01:00Z", status = QueuedEventStatus.ACKED),
            ),
        )

        assertEquals("2026-01-01T00:01:00Z", state.lastAcknowledgedEventAtRaw)
    }
}
