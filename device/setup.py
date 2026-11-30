"""Setup mode (S5): SoftAP + QR on the OLED + PIN + one ``POST /config``.

Entered when BTN1 is held while the board powers up. The board raises a WPA2
access point ``NC-<device_id>``, shows a ``WIFI:`` QR code with a PIN next to
it, and waits for the app to post the configuration. The config is validated,
written atomically and the board reboots into the normal mode; on a five-minute
timeout it reboots with the old configuration untouched.

The screen runs the panel at 0xD5=0xF0: at the default ~100 Hz the phone
camera's rolling shutter catches different scan phases and the symbol breaks
into bands; only the fast refresh was recognised in the sweep, contrast and
symbol version made no difference (ADR-0025).

The HTTP layer is split into pure helpers (parsing, routing, responses) and a
thin socket loop, so everything except the socket is covered by CPython tests.
"""

import json
import os
import socket
import time

try:
    import machine
except ImportError:  # CPython: only the pure helpers are usable
    machine = None

try:
    import network
except ImportError:  # CPython
    network = None

import config_store
import qr

FW_VERSION = "0.3.0-s5"

PORT = 80
TIMEOUT_S = 300
PIN_ATTEMPTS = 3
HEAD_MAX = 1024
BODY_MAX = 2048
TEXT_PAGE_MS = 30000

PASSWORD_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
REASONS = {
    200: "OK",
    400: "Bad Request",
    403: "Forbidden",
    404: "Not Found",
    405: "Method Not Allowed",
    413: "Payload Too Large",
    431: "Request Header Fields Too Large",
    500: "Internal Server Error",
}


def log(*args):
    print("setup:", *args)


# -- values ---------------------------------------------------------------


def format_ssid(device_id):
    return "NC-" + device_id


def wifi_payload(ssid, password):
    """``WIFI:`` URI understood by phone cameras (ZXing / Google Lens)."""
    safe_ssid = _escape(ssid)
    safe_password = _escape(password)
    return f"WIFI:T:WPA;S:{safe_ssid};P:{safe_password};;"


def _escape(text):
    out = ""
    for char in text:
        if char in "\\;,:\"":
            out += "\\"
        out += char
    return out


def random_password(length=8, urandom=os.urandom):
    return "".join(PASSWORD_CHARS[byte & 31] for byte in urandom(length))


def random_pin(urandom=os.urandom):
    value = int.from_bytes(urandom(4), "big") % 1000000
    return f"{value:06d}"


def board_id():
    """Last four bytes of the MAC as 8 lowercase hex characters."""
    return "".join(f"{byte:02x}" for byte in machine.unique_id()[-4:])


# -- PIN ------------------------------------------------------------------


class PinGuard:
    """Three attempts, then the setup session is over."""

    def __init__(self, pin, attempts=PIN_ATTEMPTS):
        self.pin = pin
        self.left = attempts
        self.blocked = False

    def check(self, candidate):
        if self.blocked:
            return False
        if isinstance(candidate, str) and candidate == self.pin:
            return True
        self.left -= 1
        if self.left <= 0:
            self.blocked = True
        return False


# -- HTTP (pure) ----------------------------------------------------------


class HttpError(Exception):
    def __init__(self, status):
        self.status = status


def parse_head(raw):
    """Parse the request line and headers of a head block."""
    lines = raw.decode().split("\r\n")
    parts = lines[0].split(" ")
    if len(parts) < 2:
        raise HttpError(400)
    method = parts[0].upper()
    path = parts[1].split("?")[0]
    headers = {}
    for line in lines[1:]:
        if not line:
            break
        if ":" in line:
            key, value = line.split(":", 1)
            headers[key.strip().lower()] = value.strip()
    return method, path, headers


def response(status, payload):
    body = json.dumps(payload)
    reason = REASONS.get(status, "Error")
    head = (
        f"HTTP/1.1 {status} {reason}\r\n"
        f"Content-Type: application/json\r\n"
        f"Content-Length: {len(body)}\r\n"
        f"Connection: close\r\n\r\n"
    )
    return head.encode() + body.encode()


def handle(method, path, body, ctx):
    """Route one request. Returns ``(status, payload)``; never raises."""
    if path in ("/", "/status"):
        if method != "GET":
            return 405, {"error": "method_not_allowed"}
        return 200, {
            "device_id": ctx["device_id"],
            "fw": ctx["fw"],
            "configured": ctx["configured"],
            "pin_required": True,
            "timeout_s": ctx["timeout_s"],
        }

    if path == "/config":
        if method != "POST":
            return 405, {"error": "method_not_allowed"}
        try:
            data = json.loads(body.decode())
        except (ValueError, UnicodeError):
            return 400, {"error": "bad_json"}
        if not isinstance(data, dict):
            return 400, {"error": "bad_json"}

        guard = ctx["guard"]
        if not guard.check(data.get("pin")):
            if guard.blocked:
                ctx["blocked"] = True
                return 403, {"error": "pin_blocked"}
            return 403, {"error": "bad_pin", "attempts_left": guard.left}

        # The board knows its own id; a client cannot change it.
        data["device_id"] = ctx["device_id"]
        try:
            config = config_store.validate(data)
        except config_store.ConfigError as exc:
            return 400, {"error": str(exc)}
        try:
            config_store.save(config)
        except OSError:
            return 500, {"error": "save_failed"}
        ctx["saved"] = config
        return 200, {"ok": True, "reboot": True}

    return 404, {"error": "not_found"}


def read_request(client):
    """Read one request from ``client``; returns ``(method, path, body)``."""
    client.settimeout(2.0)
    buffer = b""
    while b"\r\n\r\n" not in buffer:
        if len(buffer) > HEAD_MAX:
            raise HttpError(431)
        chunk = client.recv(256)
        if not chunk:
            return None
        buffer += chunk
    head, rest = buffer.split(b"\r\n\r\n", 1)
    method, path, headers = parse_head(head)
    try:
        length = int(headers.get("content-length", "0") or "0")
    except ValueError:
        raise HttpError(400)
    if length < 0 or length > BODY_MAX:
        raise HttpError(413)
    body = rest
    while len(body) < length:
        chunk = client.recv(256)
        if not chunk:
            break
        body += chunk
    return method, path, body[:length]


# -- screen ---------------------------------------------------------------


def fast_refresh(display):
    display.oled.write_cmd(0xD5)
    display.oled.write_cmd(0xF0)


def qr_page(display, symbol, pin):
    # Symbol at x=8 leaves an 8 px quiet zone on both sides; the PIN sits
    # outside it (74..127) and does not touch the code area.
    display.render_qr(symbol, ["PIN", pin], 8, 3, 2, text_x=74)


def text_page(display, ssid, password, pin, ip):
    display.render_text(
        [
            "SETUP 5 MIN",
            ssid,
            "PASS " + password,
            "PIN " + pin,
            ip,
        ]
    )


# -- socket loop ----------------------------------------------------------


def serve(display, button, ctx, port=PORT, timeout_s=TIMEOUT_S):
    """Accept requests until saved/blocked/timeout. Returns the reason."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("0.0.0.0", port))
    sock.listen(1)
    sock.settimeout(1.0)

    started = time.ticks_ms()
    text_until = None
    while True:
        now = time.ticks_ms()
        if time.ticks_diff(now, started) > timeout_s * 1000:
            return "timeout"
        if ctx.get("saved"):
            return "saved"
        if ctx.get("blocked"):
            return "pin_blocked"

        if button.poll(now):
            text_until = time.ticks_add(now, TEXT_PAGE_MS)
            text_page(display, ctx["ssid"], ctx["password"], ctx["pin"], ctx["ip"])
        elif text_until is not None and time.ticks_diff(now, text_until) >= 0:
            text_until = None
            qr_page(display, ctx["symbol"], ctx["pin"])

        try:
            client, _addr = sock.accept()
        except OSError:
            continue
        try:
            request = read_request(client)
            if request is not None:
                method, path, body = request
                status, payload = handle(method, path, body, ctx)
                client.send(response(status, payload))
                log(path, status, payload.get("error", ""))
        except HttpError as exc:
            try:
                client.send(response(exc.status, {"error": "bad_request"}))
            except OSError:
                pass
        except OSError:
            pass
        finally:
            try:
                client.close()
            except OSError:
                pass


# -- entry point ----------------------------------------------------------


def run(display, button, timeout_s=TIMEOUT_S):
    """Enter setup mode; never returns (reboots on exit).

    ``timeout_s`` is a parameter so a bench test can use a short window.
    """
    device_id = board_id()
    ssid = format_ssid(device_id)
    password = random_password()
    pin = random_pin()
    ip = "192.168.4.1"

    ap = network.WLAN(network.AP_IF)
    ap.active(True)
    time.sleep(0.3)
    ap.config(essid=ssid, password=password, authmode=network.AUTH_WPA2_PSK)
    time.sleep(1)

    symbol = qr.encode(wifi_payload(ssid, password), "M")
    fast_refresh(display)
    qr_page(display, symbol, pin)

    ctx = {
        "device_id": device_id,
        "fw": FW_VERSION,
        "configured": config_store.exists(),
        "timeout_s": timeout_s,
        "guard": PinGuard(pin),
        "ssid": ssid,
        "password": password,
        "pin": pin,
        "ip": ip,
        "symbol": symbol,
    }
    log("ssid", ssid, "pass", password, "pin", pin, "ap", ap.ifconfig())

    outcome = serve(display, button, ctx, timeout_s=timeout_s)
    log("exit", outcome)

    if outcome == "saved":
        display.render_text(["SAVED", "reboot", ssid])
        time.sleep(2)
    machine.reset()
