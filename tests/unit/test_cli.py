from __future__ import absolute_import

import sys

from airport_repl import cli


class _FakeRecord(object):
    def __init__(self, data):
        self._data = data
        for key, value in data.items():
            setattr(self, key, value)

    def as_dict(self):
        return dict(self._data)


def test_cli_returns_error_code_and_message_on_backend_failure(monkeypatch, capsys):
    class _FailingBackend(object):
        def __init__(self, interface_name=None):
            self.interface_name = interface_name

        def scan(self):
            raise RuntimeError("CoreWLAN unavailable")

    monkeypatch.setattr(cli, "CoreWLANBackend", _FailingBackend)

    exit_code = cli.main([])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "scan failed:" in captured.err


def test_cli_json_output(monkeypatch, capsys):
    class _Backend(object):
        def __init__(self, interface_name=None):
            self.interface_name = interface_name

        def scan(self):
            return [
                _FakeRecord({
                    "ssid": "EXAMPLE",
                    "bssid": "00:11:22:33:44:55",
                    "rssi": -42,
                    "channel": 36,
                    "ht": "Y",
                    "country_code": "US",
                    "security": ["WPA2"],
                    "raw": {"security_int": 4},
                })
            ]

    monkeypatch.setattr(cli, "CoreWLANBackend", _Backend)

    exit_code = cli.main(["--json"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert '"ssid": "EXAMPLE"' in captured.out
    assert '"security_int": 4' in captured.out


def test_cli_version_string_uses_optionparser_prog_token():
    parser = cli.build_parser()
    assert "%prog" in parser.version


def test_cli_security_debug_output(monkeypatch, capsys):
    class _Backend(object):
        def __init__(self, interface_name=None):
            self.interface_name = interface_name

        def scan(self):
            return [
                _FakeRecord({
                    "ssid": "EXAMPLE",
                    "bssid": "00:11:22:33:44:55",
                    "rssi": -42,
                    "channel": 36,
                    "ht": "Y",
                    "country_code": "US",
                    "security": ["WPA2"],
                    "raw": {
                        "security_mode": 3,
                        "security_type": 128,
                        "phy_mode": 4,
                        "security_type_bits": {
                            "hex": "0x0080",
                            "bits_set": [7],
                        },
                        "security_airport_label": "WPA2(PSK/AES/AES)",
                    },
                })
            ]

    monkeypatch.setattr(cli, "CoreWLANBackend", _Backend)

    exit_code = cli.main(["--security-debug"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "SECURITY DEBUG" in captured.out
    assert "SECMODE" in captured.out
    assert "128" in captured.out
    assert "WPA2(PSK/AES/AES)" in captured.out
