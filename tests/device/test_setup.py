"""Setup mode helpers: PIN guard, HTTP parsing/routing, payload helpers (S5)."""

import json

import config_store
import pytest
import setup

GOOD = {
    "ssid": "brain_fryer_2.4GHz",
    "psk": "5NCFXFGK",
    "server_host": "192.168.1.71",
    "server_port": 8000,
    "token": "dev-token",
    "utc_offset_h": 3,
}


def make_ctx(pin="123456"):
    return {
        "device_id": "64f5f24c",
        "fw": setup.FW_VERSION,
        "configured": False,
        "timeout_s": setup.TIMEOUT_S,
        "guard": setup.PinGuard(pin),
    }


def body_with(pin="123456", **changes):
    data = dict(GOOD, pin=pin)
    data.update(changes)
    return json.dumps(data).encode()


class FakeSocket:
    """Replays a byte string in small recv() chunks."""

    def __init__(self, data, chunk=17):
        self.data = data
        self.chunk = chunk
        self.closed = False

    def settimeout(self, _seconds):
        pass

    def recv(self, _size):
        part, self.data = self.data[: self.chunk], self.data[self.chunk:]
        return part

    def close(self):
        self.closed = True


def test_ssid_and_payload():
    assert setup.format_ssid("64f5f24c") == "NC-64f5f24c"
    assert (
        setup.wifi_payload("NC-64f5f24c", "B4DEJGBH")
        == "WIFI:T:WPA;S:NC-64f5f24c;P:B4DEJGBH;;"
    )


def test_payload_escapes_special_characters():
    payload = setup.wifi_payload("a;b,c:d\\e", "pass;word")
    assert payload == "WIFI:T:WPA;S:a\\;b\\,c\\:d\\\\e;P:pass\\;word;;"


def test_random_password_uses_safe_alphabet():
    password = setup.random_password(8, urandom=lambda n: bytes(range(n)))
    assert len(password) == 8
    assert all(char in setup.PASSWORD_CHARS for char in password)
    assert password == "ABCDEFGH"


def test_random_password_is_fresh_per_call():
    assert setup.random_password(8, urandom=lambda n: b"\xff" * n) == "99999999"
    assert setup.random_password(8, urandom=lambda n: b"\x00" * n) == "AAAAAAAA"


def test_random_pin_is_six_digits():
    pin = setup.random_pin(urandom=lambda n: b"\x00\x00\x00\x2a")
    assert pin == "000042"
    assert len(pin) == 6


def test_pin_guard_accepts_the_right_pin():
    guard = setup.PinGuard("123456")
    assert guard.check("123456") is True
    assert guard.left == 3


def test_pin_guard_allows_the_third_attempt():
    guard = setup.PinGuard("123456")
    assert guard.check("000000") is False
    assert guard.check(None) is False
    assert guard.left == 1
    assert guard.check("123456") is True


def test_pin_guard_blocks_after_three_failures():
    guard = setup.PinGuard("123456")
    assert guard.check("000000") is False
    assert guard.check("000001") is False
    assert guard.check("000002") is False
    assert guard.blocked is True
    assert guard.left == 0
    assert guard.check("123456") is False


def test_parse_head():
    method, path, headers = setup.parse_head(
        b"POST /config?x=1 HTTP/1.1\r\nHost: 192.168.4.1\r\nContent-Length: 12\r\n"
    )
    assert method == "POST"
    assert path == "/config"
    assert headers == {"host": "192.168.4.1", "content-length": "12"}


def test_parse_head_rejects_garbage():
    with pytest.raises(setup.HttpError) as err:
        setup.parse_head(b"nonsense")
    assert err.value.status == 400


def test_response_has_status_and_length():
    raw = setup.response(200, {"ok": True}).decode()
    head, body = raw.split("\r\n\r\n", 1)
    assert head.startswith("HTTP/1.1 200 OK")
    assert "Content-Type: application/json" in head
    assert f"Content-Length: {len(body)}" in head
    assert json.loads(body) == {"ok": True}


def test_get_status_reports_the_device():
    status, payload = setup.handle("GET", "/", b"", make_ctx())
    assert status == 200
    assert payload["device_id"] == "64f5f24c"
    assert payload["fw"] == setup.FW_VERSION
    assert payload["configured"] is False
    assert payload["pin_required"] is True


def test_get_status_rejects_post():
    status, payload = setup.handle("POST", "/", b"", make_ctx())
    assert status == 405
    assert payload["error"] == "method_not_allowed"


def test_unknown_path():
    status, payload = setup.handle("GET", "/nope", b"", make_ctx())
    assert (status, payload["error"]) == (404, "not_found")


def test_post_config_saves_and_asks_for_reboot(monkeypatch):
    saved = {}
    monkeypatch.setattr(config_store, "save", lambda data: saved.update(data))
    ctx = make_ctx()

    status, payload = setup.handle("POST", "/config", body_with(), ctx)

    assert status == 200
    assert payload == {"ok": True, "reboot": True}
    assert saved["ssid"] == GOOD["ssid"]
    assert saved["device_id"] == "64f5f24c"  # taken from the board, not the client
    assert ctx["saved"]["ssid"] == GOOD["ssid"]


def test_post_config_overrides_client_device_id(monkeypatch):
    saved = {}
    monkeypatch.setattr(config_store, "save", lambda data: saved.update(data))
    status, _payload = setup.handle(
        "POST", "/config", body_with(device_id="deadbeef"), make_ctx()
    )
    assert status == 200
    assert saved["device_id"] == "64f5f24c"


def test_post_config_rejects_bad_pin(monkeypatch):
    monkeypatch.setattr(config_store, "save", lambda data: (_ for _ in ()).throw(AssertionError))
    ctx = make_ctx()
    status, payload = setup.handle("POST", "/config", body_with(pin="999999"), ctx)
    assert status == 403
    assert payload == {"error": "bad_pin", "attempts_left": 2}
    assert "saved" not in ctx


def test_post_config_blocks_after_three_bad_pins(monkeypatch):
    ctx = make_ctx()
    setup.handle("POST", "/config", body_with(pin="000000"), ctx)
    setup.handle("POST", "/config", body_with(pin="000001"), ctx)
    status, payload = setup.handle("POST", "/config", body_with(pin="000002"), ctx)
    assert status == 403
    assert payload["error"] == "pin_blocked"
    assert ctx["blocked"] is True


def test_post_config_rejects_broken_json():
    status, payload = setup.handle("POST", "/config", b'{"pin":', make_ctx())
    assert (status, payload["error"]) == (400, "bad_json")


def test_post_config_rejects_non_object_json():
    status, payload = setup.handle("POST", "/config", b"[]", make_ctx())
    assert (status, payload["error"]) == (400, "bad_json")


def test_post_config_reports_validation_errors(monkeypatch):
    monkeypatch.setattr(config_store, "save", lambda data: None)
    status, payload = setup.handle("POST", "/config", body_with(psk="short"), make_ctx())
    assert status == 400
    assert payload["error"].startswith("psk")


def test_post_config_reports_save_errors(monkeypatch):
    def fail(_data):
        raise OSError("disk full")

    monkeypatch.setattr(config_store, "save", fail)
    status, payload = setup.handle("POST", "/config", body_with(), make_ctx())
    assert (status, payload["error"]) == (500, "save_failed")


def test_read_request_with_body():
    raw = (
        b"POST /config HTTP/1.1\r\nContent-Length: 5\r\n\r\nhello"
    )
    method, path, body = setup.read_request(FakeSocket(raw))
    assert (method, path, body) == ("POST", "/config", b"hello")


def test_read_request_without_body():
    raw = b"GET / HTTP/1.1\r\nHost: x\r\n\r\n"
    method, path, body = setup.read_request(FakeSocket(raw))
    assert (method, path, body) == ("GET", "/", b"")


def test_read_request_returns_none_on_empty_socket():
    assert setup.read_request(FakeSocket(b"")) is None


def test_read_request_rejects_huge_body():
    raw = b"POST /config HTTP/1.1\r\nContent-Length: 99999\r\n\r\n"
    with pytest.raises(setup.HttpError) as err:
        setup.read_request(FakeSocket(raw))
    assert err.value.status == 413


def test_read_request_rejects_huge_head():
    raw = b"GET / HTTP/1.1\r\n" + b"X: y\r\n" * 400
    with pytest.raises(setup.HttpError) as err:
        setup.read_request(FakeSocket(raw))
    assert err.value.status == 431
