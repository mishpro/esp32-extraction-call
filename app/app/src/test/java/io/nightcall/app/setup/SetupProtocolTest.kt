package io.nightcall.app.setup

import kotlinx.serialization.encodeToString
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Form and wire-model checks for the setup screen (S5). */
class SetupProtocolTest {

    @Test
    fun wsUrlSplitsIntoHostAndPort() {
        assertEquals("192.168.1.71" to 8000, SetupProtocol.hostAndPort("ws://192.168.1.71:8000/ws"))
        assertEquals("10.0.2.2" to 8000, SetupProtocol.hostAndPort("ws://10.0.2.2:8000/ws"))
        assertEquals("nightcall.local" to 8000, SetupProtocol.hostAndPort("ws://nightcall.local/ws"))
        assertEquals("host" to 443, SetupProtocol.hostAndPort("wss://host/ws"))
        assertEquals("host" to 80, SetupProtocol.hostAndPort("http://host/config"))
        assertEquals("host" to 8000, SetupProtocol.hostAndPort("host:8000"))
    }

    @Test
    fun badUrlsAreRejected() {
        assertNull(SetupProtocol.hostAndPort(""))
        assertNull(SetupProtocol.hostAndPort("ftp://host/x"))
        assertNull(SetupProtocol.hostAndPort("ws:///ws"))
        assertNull(SetupProtocol.hostAndPort("ws://host:notaport/ws"))
        assertNull(SetupProtocol.hostAndPort("ws://host:70000/ws"))
    }

    @Test
    fun deviceInfoParsesSnakeCase() {
        val info = SetupProtocol.json.decodeFromString<SetupProtocol.DeviceInfo>(
            """{"device_id":"64f5f24c","fw":"0.3.0-s5","configured":true,"pin_required":true,"timeout_s":300}""",
        )
        assertEquals("64f5f24c", info.deviceId)
        assertEquals("0.3.0-s5", info.fw)
        assertTrue(info.configured)
        assertTrue(info.pinRequired)
        assertEquals(300, info.timeoutS)
    }

    @Test
    fun configRequestUsesWireNamesAndOmitsDeviceId() {
        val body = SetupProtocol.json.encodeToString(
            SetupProtocol.ConfigRequest(
                pin = "123456",
                ssid = "home",
                psk = "12345678",
                serverHost = "192.168.1.71",
                serverPort = 8000,
                token = "dev-token",
            ),
        )
        assertTrue(body.contains("\"server_host\":\"192.168.1.71\""))
        assertTrue(body.contains("\"server_port\":8000"))
        assertTrue(body.contains("\"utc_offset_h\":0"))
        assertTrue(body.contains("\"pin\":\"123456\""))
        assertTrue(!body.contains("device_id"))
    }

    @Test
    fun saveResponseParsesRejection() {
        val parsed = SetupProtocol.json.decodeFromString<SetupProtocol.SaveResponse>(
            """{"error":"bad_pin","attempts_left":2}""",
        )
        assertEquals("bad_pin", parsed.error)
        assertEquals(2, parsed.attemptsLeft)
        assertTrue(!parsed.ok)
    }

    @Test
    fun validationAcceptsAGoodForm() {
        assertNull(
            SetupProtocol.validate(
                ssid = "brain_fryer_2.4GHz",
                psk = "5NCFXFGK",
                host = "192.168.1.71",
                port = "8000",
                token = "dev-token",
                pin = "123456",
            ),
        )
    }

    @Test
    fun validationRejectsBadFields() {
        val good = "correct"
        fun check(
            ssid: String = "home",
            psk: String = "12345678",
            host: String = "192.168.1.71",
            port: String = "8000",
            token: String = good,
            pin: String = "123456",
        ) = SetupProtocol.validate(ssid, psk, host, port, token, pin)

        assertNotNull(check(ssid = ""))
        assertNotNull(check(ssid = "x".repeat(33)))
        assertNotNull(check(psk = "short"))
        assertNotNull(check(psk = "x".repeat(64)))
        assertNotNull(check(host = ""))
        assertNotNull(check(host = "a b"))
        assertNotNull(check(port = "eighty"))
        assertNotNull(check(port = "0"))
        assertNotNull(check(port = "70000"))
        assertNotNull(check(token = ""))
        assertNotNull(check(token = "x".repeat(129)))
        assertNotNull(check(pin = "12345"))
        assertNotNull(check(pin = "12345a"))
    }
}
