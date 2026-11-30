"""Device configuration: ``config.json`` in flash, ``config.py`` as fallback.

Setup mode (S5) writes ``config.json`` atomically (temp file + rename) and the
normal boot prefers it. When the file is absent or broken the firmware falls
back to the checked-out ``config.py``, so development over USB keeps working
and a failed write can never brick the button.

Validation lives here so the HTTP layer only has to render the error message.
"""

import json
import os

PATH = "config.json"
TMP_PATH = "config.tmp"
VERSION = 1

SSID_MAX = 32
PSK_MIN = 8
PSK_MAX = 63
HOST_MAX = 63
TOKEN_MAX = 128
PORT_MIN = 1
PORT_MAX = 65535
OFFSET_MIN = -12
OFFSET_MAX = 14

HEX = "0123456789abcdef"


class ConfigError(ValueError):
    """Invalid or incomplete configuration; the message goes to the client."""


def _text(data, key, min_len, max_len):
    value = data.get(key)
    if not isinstance(value, str):
        raise ConfigError(f"{key}: expected a string")
    if key != "psk":
        value = value.strip()
    if not (min_len <= len(value) <= max_len):
        raise ConfigError(f"{key}: expected {min_len}..{max_len} characters")
    if key in ("server_host", "ssid") and (" " in value or "/" in value):
        raise ConfigError(f"{key}: no spaces or slashes")
    return value


def _port(data):
    value = data.get("server_port", 8000)
    if isinstance(value, str) and value.isdigit():
        value = int(value)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ConfigError("server_port: expected an integer")
    if not (PORT_MIN <= value <= PORT_MAX):
        raise ConfigError(f"server_port: expected {PORT_MIN}..{PORT_MAX}")
    return value


def _offset(data):
    value = data.get("utc_offset_h", 0)
    if isinstance(value, str) and (value.lstrip("-").isdigit()):
        value = int(value)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ConfigError("utc_offset_h: expected an integer")
    if not (OFFSET_MIN <= value <= OFFSET_MAX):
        raise ConfigError(f"utc_offset_h: expected {OFFSET_MIN}..{OFFSET_MAX}")
    return value


def _device_id(data):
    value = data.get("device_id", "")
    if not isinstance(value, str) or len(value) != 8:
        raise ConfigError("device_id: expected 8 lowercase hex characters")
    for char in value:
        if char not in HEX:
            raise ConfigError("device_id: expected 8 lowercase hex characters")
    return value


def validate(data):
    """Return a normalized copy of ``data`` or raise :class:`ConfigError`."""
    if not isinstance(data, dict):
        raise ConfigError("config: expected an object")
    return {
        "version": VERSION,
        "ssid": _text(data, "ssid", 1, SSID_MAX),
        "psk": _text(data, "psk", PSK_MIN, PSK_MAX),
        "server_host": _text(data, "server_host", 1, HOST_MAX),
        "server_port": _port(data),
        "token": _text(data, "token", 1, TOKEN_MAX),
        "device_id": _device_id(data),
        "utc_offset_h": _offset(data),
    }


def from_module(module=None):
    """Read the development fallback from ``config.py``."""
    if module is None:
        import config as module
    return validate(
        {
            "ssid": module.ssid,
            "psk": module.psk,
            "server_host": module.server_host,
            "server_port": module.server_port,
            "token": module.token,
            "device_id": module.device_id,
            "utc_offset_h": getattr(module, "utc_offset_h", 0),
        }
    )


def exists(path=PATH):
    try:
        os.stat(path)
        return True
    except OSError:
        return False


def load(path=PATH):
    """Prefer ``config.json``; fall back to ``config.py`` when it is unusable."""
    try:
        with open(path) as handle:
            return validate(json.loads(handle.read()))
    except (OSError, ValueError):
        return from_module()


def save(data, path=PATH, tmp_path=TMP_PATH):
    """Write the configuration atomically: temp file, then rename."""
    payload = json.dumps(validate(data))
    try:
        os.remove(tmp_path)
    except OSError:
        pass
    with open(tmp_path, "w") as handle:
        handle.write(payload)
        try:
            handle.flush()
        except OSError:
            pass
    try:
        # LittleFS replaces the target atomically; FAT may refuse to.
        os.rename(tmp_path, path)
    except OSError:
        try:
            os.remove(path)
        except OSError:
            pass
        os.rename(tmp_path, path)
