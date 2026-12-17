from __future__ import absolute_import

import os

from airport_repl.parse import parse_airport_scan, parse_configure_mac_scan


FIXTURE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "fixtures", "scans"
)


def _read(name):
    path = os.path.join(FIXTURE_DIR, name)
    handle = open(path, "r")
    try:
        return handle.read()
    finally:
        handle.close()


def test_parse_airport_scan_fixture():
    records = parse_airport_scan(_read("airport_s_sample_sanitized.txt"))
    assert len(records) == 4
    assert records[0]["ssid"] == "NET_ALPHA"
    assert records[0]["bssid"] == "00:11:22:33:44:55"
    assert records[0]["rssi"] == -41
    assert records[0]["channel"] == "149"
    assert records[0]["security"] == "WPA3 Personal"


def test_parse_configure_mac_fixture_and_warnings():
    parsed = parse_configure_mac_scan(_read("configure_mac_sample_sanitized.txt"))
    records = parsed["records"]
    warnings = parsed["warnings"]
    assert len(records) == 4
    assert records[3]["ssid"] == "NET_HIDDEN"
    assert records[3]["bssid"] == ""
    assert records[3]["rssi"] == -80
    assert warnings
    assert warnings[0].startswith("WARNING")
