package io.nightcall.app.setup

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/**
 * Setup mode of the button (S5, ADR-0024/0025).
 *
 * The board raises a WPA2 access point `NC-<device_id>`, answers `GET /` with
 * its identity and accepts the whole configuration in one `POST /config`.
 * Field names and limits mirror `device/config_store.py`; the app validates
 * everything first so a typo does not burn one of the three PIN attempts.
 *
 * The QR code is read by the system camera (or Google Lens); the app never
 * touches Wi-Fi itself and needs no extra permissions.
 */
object SetupProtocol {

    /** The board is always the access point's gateway in MicroPython's AP mode. */
    const val BASE_URL = "http://192.168.4.1"
    const val STATUS_PATH = "/"
    const val CONFIG_PATH = "/config"

    /** The board answers on its own network; a long timeout only freezes the UI. */
    const val CALL_TIMEOUT_MS = 4_000L

    const val SSID_MAX = 32
    const val PSK_MIN = 8
    const val PSK_MAX = 63
    const val HOST_MAX = 63
    const val TOKEN_MAX = 128
    const val PORT_MIN = 1
    const val PORT_MAX = 65_535
    const val PIN_DIGITS = 6

    /** Server clock offset sent with the config; the firmware range is -12..14. */
    const val OFFSET_DEFAULT = 0

    val json: Json = Json {
        ignoreUnknownKeys = true
        encodeDefaults = true
        explicitNulls = false
    }

    /** `GET /` body. */
    @Serializable
    data class DeviceInfo(
        @SerialName("device_id") val deviceId: String,
        val fw: String,
        val configured: Boolean = false,
        @SerialName("pin_required") val pinRequired: Boolean = true,
        @SerialName("timeout_s") val timeoutS: Int = 0,
    )

    /** `POST /config` body; `device_id` is deliberately absent — the board knows its own. */
    @Serializable
    data class ConfigRequest(
        val pin: String,
        val ssid: String,
        val psk: String,
        @SerialName("server_host") val serverHost: String,
        @SerialName("server_port") val serverPort: Int,
        val token: String,
        @SerialName("utc_offset_h") val utcOffsetH: Int = OFFSET_DEFAULT,
    )

    /** Both `200 {"ok":true,"reboot":true}` and `403 {"error":"bad_pin",…}`. */
    @Serializable
    data class SaveResponse(
        val ok: Boolean = false,
        val reboot: Boolean = false,
        val error: String? = null,
        @SerialName("attempts_left") val attemptsLeft: Int? = null,
    )

    /**
     * Split the server address the user already uses into host and port.
     *
     * Accepts `ws://host:8000/ws`, `wss://host/ws`, `http(s)://…` and a bare
     * `host:port`; a missing port falls back to 8000 for ws/wss (our server's
     * convention) and 80/443 for http/https. Returns null for anything else.
     */
    fun hostAndPort(serverUrl: String): Pair<String, Int>? {
        val trimmed = serverUrl.trim()
        if (trimmed.isEmpty()) return null
        val schemeEnd = trimmed.indexOf("://")
        val scheme = if (schemeEnd >= 0) trimmed.substring(0, schemeEnd).lowercase() else ""
        if (scheme.isNotEmpty() && scheme !in setOf("ws", "wss", "http", "https")) return null
        val rest = if (schemeEnd >= 0) trimmed.substring(schemeEnd + 3) else trimmed
        val authority = rest.substringBefore('/')
        if (authority.isEmpty()) return null
        val colon = authority.lastIndexOf(':')
        val host = if (colon > 0) authority.substring(0, colon) else authority
        if (host.isEmpty()) return null
        val port = if (colon > 0) {
            authority.substring(colon + 1).toIntOrNull() ?: return null
        } else {
            when (scheme) {
                "http" -> 80
                "https", "wss" -> 443
                else -> 8000
            }
        }
        if (port !in PORT_MIN..PORT_MAX) return null
        return host to port
    }

    /** Human-readable problem with the form, or null when everything is valid. */
    fun validate(
        ssid: String,
        psk: String,
        host: String,
        port: String,
        token: String,
        pin: String,
    ): String? {
        if (ssid.isBlank() || ssid.length > SSID_MAX) {
            return "Wi-Fi name must be 1..$SSID_MAX characters"
        }
        if (psk.length < PSK_MIN || psk.length > PSK_MAX) {
            return "Wi-Fi password must be $PSK_MIN..$PSK_MAX characters"
        }
        if (host.isBlank() || host.length > HOST_MAX || ' ' in host || '/' in host) {
            return "Server host looks wrong"
        }
        val portValue = port.trim().toIntOrNull() ?: return "Port must be a number"
        if (portValue !in PORT_MIN..PORT_MAX) return "Port must be $PORT_MIN..$PORT_MAX"
        if (token.isEmpty() || token.length > TOKEN_MAX) {
            return "Token must be 1..$TOKEN_MAX characters"
        }
        if (pin.length != PIN_DIGITS || !pin.all(Char::isDigit)) {
            return "PIN is $PIN_DIGITS digits shown on the button screen"
        }
        return null
    }
}
