package com.cognitiveclone.phone.core.network

import app.cash.turbine.test
import com.cognitiveclone.phone.core.model.domain.ConnectionMode
import com.cognitiveclone.phone.core.model.protocol.InboundFrame
import com.cognitiveclone.phone.core.model.protocol.ProtocolJson
import com.cognitiveclone.phone.core.model.protocol.ProtocolCapability
import com.cognitiveclone.phone.core.model.protocol.RegisterFrame
import com.cognitiveclone.phone.core.model.protocol.RegistrationAckFrame
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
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
import kotlin.time.Duration.Companion.seconds

/**
 * Round-trips real frames through a real OkHttp WebSocket connection against
 * [MockWebServer], proving [DeviceWebSocketClient] both sends the exact wire
 * shape the backend expects and correctly dispatches inbound frames by
 * their `type` discriminator.
 */
class DeviceWebSocketClientTest {

    private lateinit var server: MockWebServer
    private lateinit var okHttpClient: OkHttpClient
    private lateinit var client: DeviceWebSocketClient

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        okHttpClient = OkHttpClient.Builder().build()
        client = DeviceWebSocketClient(okHttpClient)
    }

    @After
    fun tearDown() {
        // Release the client's connection pool/dispatcher threads before
        // shutting the server down — otherwise server.shutdown() can race a
        // still-lingering client-side connection and fail with "Gave up
        // waiting for queue to shut down".
        okHttpClient.dispatcher.executorService.shutdown()
        okHttpClient.connectionPool.evictAll()
        server.shutdown()
    }

    @Test
    fun `connect opens the socket and receives a registration_ack frame`() = runBlocking {
        // Deliberately runBlocking, not runTest: this exercises a REAL OkHttp
        // WebSocket against a REAL MockWebServer on real background threads.
        // runTest's virtual-time TestCoroutineScheduler doesn't reliably pick
        // up channel resumptions triggered from threads it doesn't own — the
        // send succeeds (verified directly: trySend returns a success result)
        // but the collecting coroutine never gets rescheduled to consume it,
        // so Turbine times out despite nothing being wrong with the client.
        // runBlocking uses real time/dispatch, which this scenario needs.
        val receivedOnServer = mutableListOf<String>()
        var serverSideSocket: WebSocket? = null
        server.enqueue(
            MockResponse().withWebSocketUpgrade(object : WebSocketListener() {
                override fun onOpen(webSocket: WebSocket, response: Response) {
                    serverSideSocket = webSocket
                }

                override fun onMessage(webSocket: WebSocket, text: String) {
                    receivedOnServer += text
                    webSocket.send(
                        """{"type":"registration_ack","accepted":true,"sessionId":"s1","sessionToken":"t1","serverTime":"2026-01-01T00:00:00Z","reason":null}""",
                    )
                }
            }),
        )

        val url = server.url("/api/v1/devices/phone/ws").toString()

        client.connect(url).test(timeout = 5.seconds) {
            assertEquals(SocketEvent.Opened, awaitItem())

            client.sendRegister(
                RegisterFrame(
                    deviceId = "device-1",
                    deviceName = "Test Device",
                    manufacturer = "Google",
                    model = "Pixel",
                    androidVersion = "16",
                    appVersion = "0.1.0",
                    abi = "arm64-v8a",
                    connectionMode = ConnectionMode.USB_ADB,
                    pairingToken = "pairing-secret",
                    capabilities = listOf(ProtocolCapability("activity_recognition", com.cognitiveclone.phone.core.model.domain.CapabilityState.NOT_YET_VALIDATED_ON_PHYSICAL_DEVICE)),
                ),
            )

            val frameEvent = awaitItem()
            assertTrue(frameEvent is SocketEvent.Frame)
            val inbound = (frameEvent as SocketEvent.Frame).frame
            assertTrue(inbound is InboundFrame.RegistrationAck)
            val ack = (inbound as InboundFrame.RegistrationAck).frame
            assertTrue(ack.accepted)
            assertEquals("s1", ack.sessionId)
            assertEquals("t1", ack.sessionToken)

            // A brief real delay (we're in runBlocking, so this is genuine
            // wall-clock time, not skippable virtual time) before cancelling
            // gives the close handshake a chance to finish. Without it,
            // tearDown()'s server.shutdown() can race the in-flight close
            // frame and fail with "Gave up waiting for queue to shut down"
            // because the server-side connection hasn't torn down yet.
            client.close()
            delay(200)
            serverSideSocket?.close(1000, "server closing")
            delay(200)
            cancelAndIgnoreRemainingEvents()
        }

        assertEquals(1, receivedOnServer.size)
        val decoded = ProtocolJson.decodeFromString(RegisterFrame.serializer(), receivedOnServer[0])
        assertEquals("device-1", decoded.deviceId)
        assertEquals("register", decoded.type)
    }
}
