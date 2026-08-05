package com.cognitiveclone.phone.domain

import com.cognitiveclone.phone.core.database.EnqueueResult
import com.cognitiveclone.phone.core.database.QueuedEventEntity
import com.cognitiveclone.phone.core.model.domain.ConnectionState
import com.cognitiveclone.phone.core.model.domain.ConnectionStatus
import com.cognitiveclone.phone.core.model.domain.SessionInfo
import com.cognitiveclone.phone.core.model.protocol.EventFrame
import com.cognitiveclone.phone.core.model.protocol.EventPayload
import com.cognitiveclone.phone.data.ConnectionRepository
import com.cognitiveclone.phone.data.EventQueueRepository
import io.mockk.coEvery
import io.mockk.coVerify
import io.mockk.every
import io.mockk.mockk
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * [SendEvent] is the only place that decides whether a freshly-generated
 * semantic event also gets an *opportunistic* immediate-send attempt on top
 * of always being queued (Module 11's durability guarantee) — these tests
 * pin that decision (offline/queued-only vs. online/send-then-mark-sent)
 * without a live socket, per the "independently unit-testable" requirement.
 */
class SendEventTest {

    private val eventQueueRepository = mockk<EventQueueRepository>(relaxed = true)
    private val connectionRepository = mockk<ConnectionRepository>(relaxed = true)
    private val sendEvent = SendEvent(eventQueueRepository, connectionRepository)

    private val payload = EventPayload(signalType = "notification_load_score", value = 0.4)

    @Test
    fun `offline invoke enqueues but never attempts to send`() = runTest {
        every { connectionRepository.state } returns MutableStateFlow(ConnectionState(status = ConnectionStatus.DISCONNECTED))
        coEvery { eventQueueRepository.enqueue(any(), any(), any(), any()) } returns EnqueueResult.INSERTED

        val result = sendEvent("context.notification_load", payload)

        assertTrue(result is com.cognitiveclone.phone.core.common.AppResult.Success)
        coVerify(exactly = 1) { eventQueueRepository.enqueue(any(), "context.notification_load", any(), any()) }
        coVerify(exactly = 0) { eventQueueRepository.nextBatch(any()) }
        coVerify(exactly = 0) { connectionRepository.sendEventFrameNow(any()) }
    }

    @Test
    fun `online with connected session sends the oldest queued event and marks it sent`() = runTest {
        val session = SessionInfo(sessionId = "s1", sessionToken = "t1", serverTime = "2026-01-01T00:00:00Z", deviceId = "d1")
        every { connectionRepository.state } returns
            MutableStateFlow(ConnectionState(status = ConnectionStatus.CONNECTED, deviceId = "d1", session = session))
        coEvery { eventQueueRepository.enqueue(any(), any(), any(), any()) } returns EnqueueResult.INSERTED

        val entity = QueuedEventEntity(
            eventId = "e1",
            eventType = "context.notification_load",
            timestamp = "2026-01-01T00:00:00Z",
            deviceId = "d1",
            sequenceNumber = 1,
            payloadJson = "{}",
            createdAt = 0L,
        )
        coEvery { eventQueueRepository.nextBatch(1) } returns listOf(entity)
        val frame = EventFrame(
            eventId = "e1", eventType = "context.notification_load", timestamp = "2026-01-01T00:00:00Z",
            deviceId = "d1", sessionId = "s1", sessionToken = "t1", sequenceNumber = 1,
        )
        every { eventQueueRepository.toEventFrame(entity, "s1", "t1") } returns frame
        every { connectionRepository.sendEventFrameNow(frame) } returns true

        sendEvent("context.notification_load", payload)

        coVerify(exactly = 1) { connectionRepository.sendEventFrameNow(frame) }
        coVerify(exactly = 1) { eventQueueRepository.markSent("e1") }
    }

    @Test
    fun `online but socket send fails does not mark the event as sent`() = runTest {
        val session = SessionInfo(sessionId = "s1", sessionToken = "t1", serverTime = "2026-01-01T00:00:00Z", deviceId = "d1")
        every { connectionRepository.state } returns
            MutableStateFlow(ConnectionState(status = ConnectionStatus.CONNECTED, deviceId = "d1", session = session))
        coEvery { eventQueueRepository.enqueue(any(), any(), any(), any()) } returns EnqueueResult.INSERTED

        val entity = QueuedEventEntity(
            eventId = "e1",
            eventType = "context.notification_load",
            timestamp = "2026-01-01T00:00:00Z",
            deviceId = "d1",
            sequenceNumber = 1,
            payloadJson = "{}",
            createdAt = 0L,
        )
        coEvery { eventQueueRepository.nextBatch(1) } returns listOf(entity)
        val frame = EventFrame(
            eventId = "e1", eventType = "context.notification_load", timestamp = "2026-01-01T00:00:00Z",
            deviceId = "d1", sessionId = "s1", sessionToken = "t1", sequenceNumber = 1,
        )
        every { eventQueueRepository.toEventFrame(entity, "s1", "t1") } returns frame
        every { connectionRepository.sendEventFrameNow(frame) } returns false

        sendEvent("context.notification_load", payload)

        coVerify(exactly = 0) { eventQueueRepository.markSent(any()) }
    }
}
