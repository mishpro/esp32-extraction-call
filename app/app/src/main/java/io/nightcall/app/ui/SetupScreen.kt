package io.nightcall.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import io.nightcall.app.setup.SetupClient
import io.nightcall.app.setup.SetupProtocol
import io.nightcall.app.setup.SetupResult
import kotlinx.coroutines.launch

private sealed interface ProbeState {
    data object Checking : ProbeState
    data class Found(val info: SetupProtocol.DeviceInfo) : ProbeState
    data object Missing : ProbeState
}

private sealed interface SaveState {
    data object Idle : SaveState
    data object Saving : SaveState
    data class Saved(val reboot: Boolean) : SaveState
    data class Rejected(val message: String, val attemptsLeft: Int?) : SaveState
    data class Failed(val message: String) : SaveState
}

/**
 * S5: write Wi-Fi and server settings into the button without a USB cable.
 *
 * The flow is: hold BTN1 while powering the board → scan its QR code with the
 * camera → the phone joins `NC-<id>` → this screen finds the board on
 * 192.168.4.1 and posts the form. The app never switches Wi-Fi itself and asks
 * for no new permissions (ADR-0024); if the camera does not read the QR, the
 * button shows the same SSID/password as text on its screen.
 */
@Composable
fun SetupScreen(
    token: String?,
    serverUrl: String,
    onBack: () -> Unit,
) {
    val scope = rememberCoroutineScope()
    val client = remember { SetupClient() }

    var probe by remember { mutableStateOf<ProbeState>(ProbeState.Checking) }
    var save by remember { mutableStateOf<SaveState>(SaveState.Idle) }

    val initial = SetupProtocol.hostAndPort(serverUrl)
    var host by rememberSaveable { mutableStateOf(initial?.first ?: "") }
    var port by rememberSaveable { mutableStateOf((initial?.second ?: 8000).toString()) }
    var ssid by rememberSaveable { mutableStateOf("") }
    var psk by rememberSaveable { mutableStateOf("") }
    var pin by rememberSaveable { mutableStateOf("") }

    fun lookForTheButton() {
        probe = ProbeState.Checking
        scope.launch {
            probe = when (val result = client.probe()) {
                is SetupResult.Found -> ProbeState.Found(result.info)
                else -> ProbeState.Missing
            }
        }
    }

    LaunchedEffect(Unit) { lookForTheButton() }

    val problem = SetupProtocol.validate(
        ssid = ssid,
        psk = psk,
        host = host,
        port = port,
        token = token.orEmpty(),
        pin = pin,
    )

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 20.dp, vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                text = "Set up the button",
                style = MaterialTheme.typography.headlineSmall,
                modifier = Modifier.weight(1f),
            )
            OutlinedButton(onClick = onBack) { Text(text = "Back") }
        }

        when (val state = probe) {
            ProbeState.Checking -> Text(
                text = "Looking for the button at ${SetupProtocol.BASE_URL}…",
                style = MaterialTheme.typography.bodyLarge,
            )

            is ProbeState.Found -> {
                Banner(
                    text = "Button ${state.info.deviceId} · fw ${state.info.fw}",
                    container = MaterialTheme.colorScheme.secondaryContainer,
                    content = MaterialTheme.colorScheme.onSecondaryContainer,
                )
                if (state.info.configured) {
                    Text(
                        text = "This button already has a configuration; saving replaces it.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }

            ProbeState.Missing -> {
                Banner(
                    text = "BUTTON NOT FOUND",
                    container = MaterialTheme.colorScheme.tertiaryContainer,
                    content = MaterialTheme.colorScheme.onTertiaryContainer,
                )
                Text(
                    text = "1. Unplug the button, hold BTN1 and plug it back in.\n" +
                        "2. Scan the QR code on its screen with the camera " +
                        "(Google Lens usually works better than the stock scanner).\n" +
                        "3. Join the NC-… network; the phone will warn that it has no internet.\n" +
                        "4. If the QR is not readable, press BTN1 once — the screen shows " +
                        "the network name and password as text.",
                    style = MaterialTheme.typography.bodyMedium,
                )
                OutlinedButton(onClick = { lookForTheButton() }) {
                    Text(text = "Retry")
                }
            }
        }

        if (probe is ProbeState.Found) {
            HorizontalDivider()

            OutlinedTextField(
                value = ssid,
                onValueChange = { ssid = it.take(SetupProtocol.SSID_MAX) },
                modifier = Modifier.fillMaxWidth(),
                label = { Text(text = "Home Wi-Fi name (2.4 GHz)") },
                singleLine = true,
            )
            OutlinedTextField(
                value = psk,
                onValueChange = { psk = it.take(SetupProtocol.PSK_MAX) },
                modifier = Modifier.fillMaxWidth(),
                label = { Text(text = "Home Wi-Fi password") },
                singleLine = true,
                visualTransformation = PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
            )
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                OutlinedTextField(
                    value = host,
                    onValueChange = { host = it },
                    modifier = Modifier.weight(2f),
                    label = { Text(text = "Server host") },
                    singleLine = true,
                )
                OutlinedTextField(
                    value = port,
                    onValueChange = { port = it.filter(Char::isDigit).take(5) },
                    modifier = Modifier.weight(1f),
                    label = { Text(text = "Port") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                )
            }
            OutlinedTextField(
                value = pin,
                onValueChange = { pin = it.filter(Char::isDigit).take(SetupProtocol.PIN_DIGITS) },
                modifier = Modifier.fillMaxWidth(),
                label = { Text(text = "PIN from the button screen") },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
            )

            problem?.let {
                Text(
                    text = it,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error,
                )
            }

            val saving = save == SaveState.Saving
            Button(
                onClick = {
                    val request = SetupProtocol.ConfigRequest(
                        pin = pin,
                        ssid = ssid.trim(),
                        psk = psk,
                        serverHost = host.trim(),
                        serverPort = port.toIntOrNull() ?: 0,
                        token = token.orEmpty(),
                    )
                    save = SaveState.Saving
                    scope.launch {
                        save = when (val result = client.save(request)) {
                            is SetupResult.Saved -> SaveState.Saved(result.reboot)
                            is SetupResult.Rejected -> SaveState.Rejected(
                                result.error,
                                result.attemptsLeft,
                            )
                            is SetupResult.Failed -> SaveState.Failed(result.message)
                            SetupResult.NotReachable -> SaveState.Failed("no answer from the button")
                            is SetupResult.Found -> SaveState.Failed("unexpected answer")
                        }
                    }
                },
                modifier = Modifier.fillMaxWidth(),
                enabled = problem == null && token != null && !saving,
            ) {
                Text(text = if (saving) "Saving…" else "Save to button")
            }

            if (token == null) {
                Text(
                    text = "The server token is not provisioned: build with " +
                        "-Pnightcall.token=… first.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error,
                )
            }

            when (val state = save) {
                SaveState.Idle, SaveState.Saving -> Unit
                is SaveState.Saved -> Banner(
                    text = "SAVED — the button is rebooting. Bring the phone back to your " +
                        "home Wi-Fi; the button will connect to the server by itself.",
                    container = MaterialTheme.colorScheme.primaryContainer,
                    content = MaterialTheme.colorScheme.onPrimaryContainer,
                )
                is SaveState.Rejected -> Banner(
                    text = buildString {
                        append("REJECTED: ").append(state.message)
                        state.attemptsLeft?.let { append(" (").append(it).append(" attempts left)") }
                    },
                    container = MaterialTheme.colorScheme.errorContainer,
                    content = MaterialTheme.colorScheme.onErrorContainer,
                )
                is SaveState.Failed -> Banner(
                    text = "FAILED: ${state.message}",
                    container = MaterialTheme.colorScheme.errorContainer,
                    content = MaterialTheme.colorScheme.onErrorContainer,
                )
            }

            Spacer(modifier = Modifier.height(8.dp))
            Text(
                text = "The button's network has no internet access: mobile data may stay " +
                    "the default route, and the phone will show a warning. That is expected.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun Banner(text: String, container: Color, content: Color) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = container,
        contentColor = content,
        shape = MaterialTheme.shapes.small,
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.titleSmall,
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
        )
    }
}
