from __future__ import absolute_import

import os

from airport_repl.match import match_records
from airport_repl.parse import parse_airport_scan, parse_configure_mac_scan
from airport_repl.report import mapping_rows, render_mapping_table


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


def test_match_records_prefers_ssid_bssid_then_ssid_only():
    airport_records = parse_airport_scan(_read("airport_s_sample_sanitized.txt"))
    corewlan_records = parse_configure_mac_scan(
        _read("configure_mac_sample_sanitized.txt")
    )["records"]

    matched = match_records(airport_records, corewlan_records)
    assert len(matched["matches"]) == 4
    assert len(matched["only_airport"]) == 0
    assert len(matched["only_corewlan"]) == 0

    has_ssid_only = False
    for item in matched["matches"]:
        if item["airport"]["ssid"] == "NET_HIDDEN":
            has_ssid_only = item["match_type"] == "ssid_only"
    assert has_ssid_only


def test_mapping_table_contains_expected_columns():
    airport_records = parse_airport_scan(_read("airport_s_sample_sanitized.txt"))
    corewlan_records = parse_configure_mac_scan(
        _read("configure_mac_sample_sanitized.txt")
    )["records"]
    matched = match_records(airport_records, corewlan_records)

    rows = mapping_rows(matched)
    table = render_mapping_table(rows)

    assert "SSID" in table
    assert "A_RSSI" in table
    assert "C_RSSI" in table
    assert "UNEXPLAINED" in table
    assert "security internals" in table.lower()
