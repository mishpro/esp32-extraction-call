package io.nightcall.app.setup

import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerializationException
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody

/** Outcome of talking to the button in setup mode. */
sealed interface SetupResult {

    /** `GET /` succeeded: the board is reachable and shows its identity. */
    data class Found(val info: SetupProtocol.DeviceInfo) : SetupResult

    /** No answer on 192.168.4.1 — the phone is not on the button's network. */
    data object NotReachable : SetupResult

    /** `200 {"ok":true,"reboot":true}` — the board is writing the config and rebooting. */
    data class Saved(val reboot: Boolean) : SetupResult

    /** The board refused the request: wrong PIN, invalid field, or too many attempts. */
    data class Rejected(val error: String, val attemptsLeft: Int?) : SetupResult

    /** Transport or protocol failure that is not a rejection. */
    data class Failed(val message: String) : SetupResult
}

/**
 * Tiny HTTP client for the button's setup mode (S5).
 *
 * Only two calls exist: `GET /` to see whether the board is there, and one
 * `POST /config` that carries the whole configuration. Everything runs on the
 * board's own access point, so the client is pinned to [SetupProtocol.BASE_URL]
 * and uses short timeouts.
 */
class SetupClient(
    private val baseUrl: String = SetupProtocol.BASE_URL,
    private val client: OkHttpClient = defaultClient(),
) {

    suspend fun probe(): SetupResult = withContext(Dispatchers.IO) {
        try {
            client.newCall(statusRequest()).execute().use { response ->
                val body = response.body.string()
                if (response.code != 200) {
                    return@use SetupResult.NotReachable
                }
                SetupResult.Found(SetupProtocol.json.decodeFromString<SetupProtocol.DeviceInfo>(body))
            }
        } catch (exc: IOException) {
            SetupResult.NotReachable
        } catch (exc: SerializationException) {
            SetupResult.NotReachable
        } catch (exc: IllegalArgumentException) {
            SetupResult.NotReachable
        }
    }

    suspend fun save(config: SetupProtocol.ConfigRequest): SetupResult = withContext(Dispatchers.IO) {
        try {
            client.newCall(configRequest(config)).execute().use { response ->
                parseSave(response.code, response.body.string())
            }
        } catch (exc: IOException) {
            SetupResult.Failed(exc.message ?: "network error")
        }
    }

    /** `GET /` — pure request construction, covered by JVM tests. */
    fun statusRequest(): Request =
        Request.Builder().url(baseUrl.trimEnd('/') + SetupProtocol.STATUS_PATH).get().build()

    /** `POST /config` with the JSON body from [SetupProtocol.ConfigRequest]. */
    fun configRequest(config: SetupProtocol.ConfigRequest): Request {
        val payload = SetupProtocol.json
            .encodeToString(SetupProtocol.ConfigRequest.serializer(), config)
            .toRequestBody(JSON_TYPE)
        return Request.Builder()
            .url(baseUrl.trimEnd('/') + SetupProtocol.CONFIG_PATH)
            .post(payload)
            .build()
    }

    /** Map the HTTP answer to a result without touching the network. */
    fun parseSave(code: Int, body: String): SetupResult {
        val parsed = try {
            SetupProtocol.json.decodeFromString<SetupProtocol.SaveResponse>(body)
        } catch (exc: SerializationException) {
            null
        } catch (exc: IllegalArgumentException) {
            null
        }
        return when {
            code == 200 && parsed?.ok == true -> SetupResult.Saved(parsed.reboot)
            parsed?.error != null -> SetupResult.Rejected(parsed.error, parsed.attemptsLeft)
            else -> SetupResult.Failed("HTTP $code")
        }
    }

    companion object {
        private val JSON_TYPE = "application/json; charset=utf-8".toMediaType()

        fun defaultClient(): OkHttpClient = OkHttpClient.Builder()
            .callTimeout(SetupProtocol.CALL_TIMEOUT_MS, TimeUnit.MILLISECONDS)
            .connectTimeout(SetupProtocol.CALL_TIMEOUT_MS, TimeUnit.MILLISECONDS)
            .readTimeout(SetupProtocol.CALL_TIMEOUT_MS, TimeUnit.MILLISECONDS)
            .retryOnConnectionFailure(false)
            .build()
    }
}
