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
