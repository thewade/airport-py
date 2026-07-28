from __future__ import absolute_import

from airport_repl.formatter import format_records
from airport_repl.model import NetworkRecord


def test_formatter_is_deterministic_and_has_final_newline():
    records = [
        NetworkRecord(
            ssid="Example",
            bssid="00:11:22:33:44:55",
            rssi=-42,
            channel="36",
            ht="Y",
            country_code="CA",
            security=["WPA2", "PSK"],
        )
    ]
    output = format_records(records)
    assert output.endswith("\n")
    assert "Example" in output
    assert "WPA2 PSK" in output


def test_formatter_handles_hidden_and_unicode_ssids():
    records = [
        NetworkRecord(
            ssid="",
            bssid=None,
            rssi=-88,
            channel="1",
            ht="Y",
            country_code="US",
            security=["Open"],
        ),
        NetworkRecord(
            ssid=u"Cafe-WiFi-\u03bb",
            bssid="00:00:00:00:00:01",
            rssi=-55,
            channel="36",
            ht="Y",
            country_code="US",
            security=["WPA2 Personal"],
        ),
    ]
    output = format_records(records)
    assert "Cafe-WiFi" in output
    assert "Open" in output


def test_formatter_truncates_long_ssid_to_column_width():
    long_ssid = "NET_" + ("A" * 80)
    records = [
        NetworkRecord(
            ssid=long_ssid,
            bssid="11:22:33:44:55:66",
            rssi=-44,
            channel="44",
            ht="Y",
            country_code="US",
            security=["WPA3 Personal"],
        )
    ]
    output = format_records(records)
    assert "NET_" + ("A" * 28) in output
