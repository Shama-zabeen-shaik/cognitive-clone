package com.cognitiveclone.phone.data

import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import com.cognitiveclone.phone.core.common.DefaultDispatcherProvider
import com.cognitiveclone.phone.core.database.CognitiveCloneDatabase
import com.cognitiveclone.phone.core.database.QueuedEventDao
import com.cognitiveclone.phone.core.database.QueuedEventEntity
import com.cognitiveclone.phone.core.database.QueuedEventStatus
import com.cognitiveclone.phone.core.model.domain.ConnectionStatus
import com.cognitiveclone.phone.core.model.domain.DeviceIdentity
import com.cognitiveclone.phone.core.model.protocol.EventAckFrame
import com.cognitiveclone.phone.core.model.protocol.EventBatchFrame
import com.cognitiveclone.phone.core.model.protocol.ProtocolJson
import com.cognitiveclone.phone.core.network.ConnectionProfileStore
import com.cognitiveclone.phone.core.network.DeviceWebSocketClient
import com.cognitiveclone.phone.core.network.PairingTokenClient
import com.cognitiveclone.phone.core.network.SecureTokenStore
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import okhttp3.OkHttpClient
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/**
 * Module 11 end to end, against a real OkHttp WebSocket + MockWebServer
 * (real threads/time -- see [DeviceWebSocketClientTest]'s doc comment for
 * why this must be `runBlocking`, not `runTest`): a pre-queued offline
 * event is drained as an `event_batch` on registration and marked ACKED
 * once the server's `event_ack` arrives, with no manual wiring beyond
 * calling [ConnectionRepository.connect].
 */
@RunWith(RobolectricTestRunner::class)
@Config(manifest = Config.NONE)
class ConnectionRepositoryLiveSocketTest {

    private lateinit var server: MockWebServer
    private lateinit var okHttpClient: OkHttpClient
    private lateinit var database: CognitiveCloneDatabase
    private lateinit var queuedEventDao: QueuedEventDao
    private lateinit var repository: ConnectionRepository

    private class InMemorySecureTokenStore : SecureTokenStore {
        private var pairingToken: String? = null
        private var sessionToken: String? = null
        override fun getPairingToken(): String? = pairingToken
        override fun setPairingToken(token: String?) { pairingToken = token }
        override fun getSessionToken(): String? = sessionToken
        override fun setSessionToken(token: String?) { sessionToken = token }
        override fun clear() { pairingToken = null; sessionToken = null }
    }

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        okHttpClient = OkHttpClient.Builder().build()

        database = Room.inMemoryDatabaseBuilder(
            ApplicationProvider.getApplicationContext(),
            CognitiveCloneDatabase::class.java,
        ).allowMainThreadQueries().build()
        queuedEventDao = database.queuedEventDao()

        val context = ApplicationProvider.getApplicationContext<android.content.Context>()
        repository = ConnectionRepository(
            webSocketClient = DeviceWebSocketClient(okHttpClient),
            connectionProfileStore = ConnectionProfileStore(context),
            secureTokenStore = InMemorySecureTokenStore(),
            queuedEventDao = queuedEventDao,
            eventQueueRepository = EventQueueRepository(queuedEventDao, com.cognitiveclone.phone.data.SequenceNumberProvider(context)),
            sessionFeatureAggregatorHolder = SessionFeatureAggregatorHolder(),
            pairingTokenClient = PairingTokenClient(okHttpClient),
            dispatcherProvider = DefaultDispatcherProvider(),
        )
    }

    @After
    fun tearDown() {
        repository.disconnect()
        okHttpClient.dispatcher.executorService.shutdown()
        okHttpClient.connectionPool.evictAll()
        server.shutdown()
        database.close()
    }

    private suspend fun waitUntil(timeoutMs: Long = 5_000L, condition: suspend () -> Boolean) {
        withTimeout(timeoutMs) {
            while (!condition()) delay(20)
        }
    }

    @Test
    fun `a pre-queued offline event is drained and acked on registration`() = runBlocking {
        queuedEventDao.enqueue(
            QueuedEventEntity(
                eventId = "offline-1",
                eventType = "context.notification_load",
                timestamp = "2026-01-01T09:00:00Z",
                deviceId = "device-1",
                sequenceNumber = 1,
                payloadJson = """{"signal_type":"notification_load_score","value":0.4}""",
                createdAt = 0L,
            ),
        )

        var serverSideSocket: WebSocket? = null
        server.enqueue(
            MockResponse().withWebSocketUpgrade(object : WebSocketListener() {
                override fun onOpen(webSocket: WebSocket, response: Response) {
                    serverSideSocket = webSocket
                }

                override fun onMessage(webSocket: WebSocket, text: String) {
                    val element = ProtocolJson.parseToJsonElement(text)
                    val type = (element as? kotlinx.serialization.json.JsonObject)
                        ?.get("type")?.let { (it as? kotlinx.serialization.json.JsonPrimitive)?.content }
                    when (type) {
                        "register" -> webSocket.send(
                            """{"type":"registration_ack","accepted":true,"sessionId":"sess-1","sessionToken":"tok-1","serverTime":"2026-01-01T00:00:00Z","reason":null}""",
                        )
                        "event_batch" -> {
                            val batch = ProtocolJson.decodeFromString(EventBatchFrame.serializer(), text)
                            batch.events.forEach { event ->
                                webSocket.send(
                                    ProtocolJson.encodeToString(
                                        EventAckFrame.serializer(),
                                        EventAckFrame(eventId = event.eventId, status = com.cognitiveclone.phone.core.model.protocol.EventAckStatus.ACCEPTED),
                                    ),
                                )
                            }
                        }
                    }
                }
            }),
        )

        val port = server.port
        val profileStore = ConnectionProfileStore(ApplicationProvider.getApplicationContext())
        profileStore.updateHost("127.0.0.1")
        profileStore.updatePort(port)

        repository.connect(
            identity = DeviceIdentity(
                deviceId = "device-1",
                deviceName = "Test Device",
                manufacturer = "Google",
                model = "Pixel",
                androidVersion = "16",
                appVersion = "0.1.0-test",
                abi = "arm64-v8a",
            ),
            pairingToken = "pairing-secret",
            capabilities = emptyList(),
        )

        waitUntil { repository.state.value.status == ConnectionStatus.CONNECTED }
        waitUntil { queuedEventDao.findById("offline-1")?.status == QueuedEventStatus.ACKED }

        assertEquals(QueuedEventStatus.ACKED, queuedEventDao.findById("offline-1")?.status)
        assertTrue(repository.state.value.lastSyncAtEpochMs != null)

        serverSideSocket?.close(1000, "test done")
        Unit
    }
}
