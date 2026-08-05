package com.cognitiveclone.phone.data

import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import com.cognitiveclone.phone.core.common.DefaultDispatcherProvider
import com.cognitiveclone.phone.core.database.CognitiveCloneDatabase
import com.cognitiveclone.phone.core.database.QueuedEventDao
import com.cognitiveclone.phone.core.model.domain.ConnectionMode
import com.cognitiveclone.phone.core.model.domain.ConnectionStatus
import com.cognitiveclone.phone.core.model.domain.SessionInfo
import com.cognitiveclone.phone.core.network.DeviceWebSocketClient
import com.cognitiveclone.phone.core.network.SecureTokenStore
import kotlinx.coroutines.test.runTest
import okhttp3.OkHttpClient
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** Fully real, in-memory [SecureTokenStore] double — no Keystore/Tink involvement. */
private class InMemorySecureTokenStore : SecureTokenStore {
    private var pairingToken: String? = null
    private var sessionToken: String? = null
    override fun getPairingToken(): String? = pairingToken
    override fun setPairingToken(token: String?) { pairingToken = token }
    override fun getSessionToken(): String? = sessionToken
    override fun setSessionToken(token: String?) { sessionToken = token }
    override fun clear() { pairingToken = null; sessionToken = null }
}

@RunWith(RobolectricTestRunner::class)
@Config(manifest = Config.NONE)
class ConnectionRepositoryTest {

    private lateinit var database: CognitiveCloneDatabase
    private lateinit var queuedEventDao: QueuedEventDao
    private lateinit var secureTokenStore: InMemorySecureTokenStore
    private lateinit var repository: ConnectionRepository

    @Before
    fun setUp() {
        database = Room.inMemoryDatabaseBuilder(
            ApplicationProvider.getApplicationContext(),
            CognitiveCloneDatabase::class.java,
        ).allowMainThreadQueries().build()
        queuedEventDao = database.queuedEventDao()
        secureTokenStore = InMemorySecureTokenStore()

        repository = ConnectionRepository(
            webSocketClient = DeviceWebSocketClient(OkHttpClient.Builder().build()),
            connectionProfileStore = com.cognitiveclone.phone.core.network.ConnectionProfileStore(
                ApplicationProvider.getApplicationContext(),
            ),
            secureTokenStore = secureTokenStore,
            queuedEventDao = queuedEventDao,
            eventQueueRepository = EventQueueRepository(
                queuedEventDao,
                SequenceNumberProvider(ApplicationProvider.getApplicationContext()),
            ),
            sessionFeatureAggregatorHolder = SessionFeatureAggregatorHolder(),
            pairingTokenClient = com.cognitiveclone.phone.core.network.PairingTokenClient(OkHttpClient.Builder().build()),
            dispatcherProvider = DefaultDispatcherProvider(),
        )
    }

    @After
    fun tearDown() {
        database.close()
    }

    @Test
    fun `initial state is disconnected with no session`() {
        val state = repository.state.value
        assertEquals(ConnectionStatus.DISCONNECTED, state.status)
        assertNull(state.session)
        assertEquals(0, state.queueSize)
    }

    @Test
    fun `onConnecting transitions to CONNECTING and records device identity`() {
        repository.onConnecting("device-1", ConnectionMode.WIFI)
        val state = repository.state.value
        assertEquals(ConnectionStatus.CONNECTING, state.status)
        assertEquals("device-1", state.deviceId)
        assertEquals(ConnectionMode.WIFI, state.connectionMode)
    }

    @Test
    fun `full happy path transitions from connecting through registering to connected`() {
        repository.onConnecting("device-1", ConnectionMode.USB_ADB)
        assertEquals(ConnectionStatus.CONNECTING, repository.state.value.status)

        repository.onRegistering()
        assertEquals(ConnectionStatus.REGISTERING, repository.state.value.status)

        val session = SessionInfo("sess-1", "tok-1", "2026-01-01T00:00:00Z", "device-1")
        repository.onRegistered(session)

        val state = repository.state.value
        assertEquals(ConnectionStatus.CONNECTED, state.status)
        assertEquals(session, state.session)
        assertNotNull(state.sessionStartedAtEpochMs)
        assertNull(state.lastError)
    }

    @Test
    fun `onRegistrationRejected transitions to REJECTED and clears session with reason`() {
        repository.onConnecting("device-1", ConnectionMode.USB_ADB)
        repository.onRegistrationRejected("invalid_pairing_token")

        val state = repository.state.value
        assertEquals(ConnectionStatus.REJECTED, state.status)
        assertNull(state.session)
        assertEquals("invalid_pairing_token", state.lastError)
    }

    @Test
    fun `onDisconnected without an error returns to DISCONNECTED and computes session duration`() {
        val session = SessionInfo("sess-1", "tok-1", "2026-01-01T00:00:00Z", "device-1")
        repository.onRegistered(session, nowEpochMs = 1_000L)
        repository.onDisconnected(error = null, nowEpochMs = 5_000L)

        val state = repository.state.value
        assertEquals(ConnectionStatus.DISCONNECTED, state.status)
        assertNull(state.session)
        assertEquals(4_000L, state.sessionDurationMs)
    }

    @Test
    fun `onDisconnected with an error transitions to RECONNECTING instead of DISCONNECTED`() {
        repository.onRegistered(SessionInfo("s", "t", "2026-01-01T00:00:00Z", "d"))
        repository.onDisconnected(error = "socket reset")

        val state = repository.state.value
        assertEquals(ConnectionStatus.RECONNECTING, state.status)
        assertEquals("socket reset", state.lastError)
    }

    @Test
    fun `onHeartbeatSent and onSyncCompleted record their timestamps independently`() {
        repository.onHeartbeatSent(nowEpochMs = 111L)
        repository.onSyncCompleted(nowEpochMs = 222L)

        val state = repository.state.value
        assertEquals(111L, state.lastHeartbeatAtEpochMs)
        assertEquals(222L, state.lastSyncAtEpochMs)
    }

    @Test
    fun `refreshQueueSize reads the active count from the queued event DAO`() = runTest {
        queuedEventDao.enqueue(
            com.cognitiveclone.phone.core.database.QueuedEventEntity(
                eventId = "e1",
                eventType = "context.notification_load",
                timestamp = "2026-01-01T00:00:00Z",
                deviceId = "device-1",
                sequenceNumber = 1,
                payloadJson = "{}",
                createdAt = 0L,
            ),
        )

        repository.refreshQueueSize()

        assertEquals(1, repository.state.value.queueSize)
    }

    @Test
    fun `reset returns the state flow to its fresh default`() {
        repository.onConnecting("device-1", ConnectionMode.WIFI)
        repository.onRegistered(SessionInfo("s", "t", "2026-01-01T00:00:00Z", "device-1"))

        repository.reset()

        val state = repository.state.value
        assertEquals(ConnectionStatus.DISCONNECTED, state.status)
        assertNull(state.deviceId)
        assertNull(state.session)
        assertTrue(state.queueSize == 0)
    }
}
