package io.nightcall.app.setup

import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.Request
import okio.Buffer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/**
 * HTTP-level checks for [SetupClient] without a phone: MockWebServer plays the
 * board's setup mode, so the request shape and both answer paths are covered.
 */
class SetupClientTest {

    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.close()
    }

    private fun client() = SetupClient(baseUrl = server.url("/").toString().trimEnd('/'))

    private fun config() = SetupProtocol.ConfigRequest(
        pin = "123456",
        ssid = "brain_fryer_2.4GHz",
        psk = "5NCFXFGK",
        serverHost = "192.168.1.71",
        serverPort = 8000,
        token = "dev-token",
    )

    private fun bodyOf(request: Request): String {
        val buffer = Buffer()
        request.body?.writeTo(buffer)
        return buffer.readUtf8()
    }

    @Test
    fun probeReturnsDeviceInfo() = runBlocking {
        server.enqueue(
            MockResponse.Builder()
                .code(200)
                .body("""{"device_id":"64f5f24c","fw":"0.3.0-s5","configured":false,"pin_required":true,"timeout_s":300}""")
                .build(),
        )

        val result = client().probe()

        assertTrue(result is SetupResult.Found)
        val info = (result as SetupResult.Found).info
        assertEquals("64f5f24c", info.deviceId)
        assertEquals("0.3.0-s5", info.fw)
        assertEquals(300, info.timeoutS)
    }

    @Test
    fun probeTreatsErrorsAndGarbageAsUnreachable() = runBlocking {
        server.enqueue(MockResponse.Builder().code(500).body("nope").build())
        assertEquals(SetupResult.NotReachable, client().probe())

        server.enqueue(MockResponse.Builder().code(200).body("not json").build())
        assertEquals(SetupResult.NotReachable, client().probe())
    }

    @Test
    fun saveReportsAcceptedConfig() = runBlocking {
        server.enqueue(MockResponse.Builder().code(200).body("""{"ok":true,"reboot":true}""").build())

        assertEquals(SetupResult.Saved(true), client().save(config()))
    }

    @Test
    fun saveReportsRejectedPinWithAttemptsLeft() = runBlocking {
        server.enqueue(
            MockResponse.Builder().code(403).body("""{"error":"bad_pin","attempts_left":2}""").build(),
        )

        assertEquals(SetupResult.Rejected("bad_pin", 2), client().save(config()))
    }

    @Test
    fun saveReportsValidationErrors() = runBlocking {
        server.enqueue(
            MockResponse.Builder().code(400).body("""{"error":"psk: expected 8..63 characters"}""").build(),
        )

        val result = client().save(config())

        assertTrue(result is SetupResult.Rejected)
        assertEquals("psk: expected 8..63 characters", (result as SetupResult.Rejected).error)
    }

    @Test
    fun requestShapeMatchesTheFirmware() {
        val status = client().statusRequest()
        assertEquals("GET", status.method)
        assertEquals("/", status.url.encodedPath)

        val save = client().configRequest(config())
        assertEquals("POST", save.method)
        assertEquals("/config", save.url.encodedPath)
        assertEquals("application/json; charset=utf-8", save.body?.contentType().toString())

        val body = bodyOf(save)
        assertTrue(body.contains("\"server_host\":\"192.168.1.71\""))
        assertTrue(body.contains("\"server_port\":8000"))
        assertTrue(body.contains("\"pin\":\"123456\""))
        assertTrue(!body.contains("device_id"))
    }
}
