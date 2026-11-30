"""config.json: validation, atomic save and the config.py fallback (S5)."""

import json

import config_store
import pytest

GOOD = {
    "ssid": "brain_fryer_2.4GHz",
    "psk": "5NCFXFGK",
    "server_host": "192.168.1.71",
    "server_port": 8000,
    "token": "dev-token",
    "device_id": "64f5f24c",
    "utc_offset_h": 3,
}


def test_validate_returns_normalized_copy():
    data = dict(GOOD, server_port="8000", utc_offset_h="-2", ssid="  home  ")
    result = config_store.validate(data)
    assert result == {
        "version": 1,
        "ssid": "home",
        "psk": "5NCFXFGK",
        "server_host": "192.168.1.71",
        "server_port": 8000,
        "token": "dev-token",
        "device_id": "64f5f24c",
        "utc_offset_h": -2,
    }


def test_validate_defaults_offset_and_port():
    data = dict(GOOD)
    data.pop("utc_offset_h")
    data.pop("server_port")
    result = config_store.validate(data)
    assert result["utc_offset_h"] == 0
    assert result["server_port"] == 8000


def test_psk_keeps_surrounding_spaces():
    result = config_store.validate(dict(GOOD, psk=" pass word "))
    assert result["psk"] == " pass word "


@pytest.mark.parametrize(
    "field,value",
    [
        ("ssid", ""),
        ("ssid", "x" * 33),
        ("ssid", "two words"),
        ("ssid", 5),
        ("psk", "short"),
        ("psk", "x" * 64),
        ("server_host", ""),
        ("server_host", "a/b"),
        ("server_port", 0),
        ("server_port", 70000),
        ("server_port", "eighty"),
        ("token", ""),
        ("token", "x" * 129),
        ("device_id", "64F5F24C"),
        ("device_id", "64f5f24"),
        ("device_id", "64f5f24g"),
        ("utc_offset_h", 15),
        ("utc_offset_h", -13),
    ],
)
def test_validate_rejects_bad_values(field, value):
    with pytest.raises(config_store.ConfigError):
        config_store.validate(dict(GOOD, **{field: value}))


def test_validate_rejects_non_object():
    with pytest.raises(config_store.ConfigError):
        config_store.validate(["not", "a", "dict"])


def test_save_writes_json_and_load_reads_it(tmp_path):
    path = str(tmp_path / "config.json")
    tmp = str(tmp_path / "config.tmp")
    config_store.save(GOOD, path=path, tmp_path=tmp)
    assert json.loads((tmp_path / "config.json").read_text())["ssid"] == GOOD["ssid"]
    assert not (tmp_path / "config.tmp").exists()
    assert config_store.load(path=path) == config_store.validate(GOOD)


def test_save_replaces_existing_file(tmp_path):
    path = str(tmp_path / "config.json")
    tmp = str(tmp_path / "config.tmp")
    config_store.save(GOOD, path=path, tmp_path=tmp)
    config_store.save(dict(GOOD, ssid="other"), path=path, tmp_path=tmp)
    assert config_store.load(path=path)["ssid"] == "other"


def test_load_falls_back_when_file_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(config_store, "from_module", lambda: {"fallback": True})
    assert config_store.load(path=str(tmp_path / "absent.json")) == {"fallback": True}


def test_load_falls_back_when_file_is_broken(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text('{"ssid": "cut')
    monkeypatch.setattr(config_store, "from_module", lambda: {"fallback": True})
    assert config_store.load(path=str(path)) == {"fallback": True}


def test_load_falls_back_when_file_is_invalid(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(dict(GOOD, psk="short")))
    monkeypatch.setattr(config_store, "from_module", lambda: {"fallback": True})
    assert config_store.load(path=str(path)) == {"fallback": True}


def test_from_module_reads_config_py():
    module = type(
        "cfg",
        (),
        {
            "ssid": GOOD["ssid"],
            "psk": GOOD["psk"],
            "server_host": GOOD["server_host"],
            "server_port": GOOD["server_port"],
            "token": GOOD["token"],
            "device_id": GOOD["device_id"],
        },
    )
    result = config_store.from_module(module)
    assert result["utc_offset_h"] == 0
    assert result["device_id"] == GOOD["device_id"]


def test_exists_reports_the_file(tmp_path):
    path = str(tmp_path / "config.json")
    assert config_store.exists(path=path) is False
    (tmp_path / "config.json").write_text("{}")
    assert config_store.exists(path=path) is True
