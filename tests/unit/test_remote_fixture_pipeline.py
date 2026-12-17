from __future__ import absolute_import

import json
import os

from airport_repl.match import match_records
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


def test_remote_fixture_metadata_is_present():
    metadata_text = _read("remote_2026-07-28_metadata.json")
    metadata = json.loads(metadata_text)
    assert metadata["host"] == "wades-mbp"
    assert metadata["interface"] == "en0"


def test_remote_fixture_parse_and_match_pipeline():
    airport_records = parse_airport_scan(
        _read("remote_2026-07-28_airport_sanitized.txt")
    )
    corewlan_records = parse_configure_mac_scan(
        _read("remote_2026-07-28_configure_mac_sanitized.txt")
    )["records"]

    matched = match_records(airport_records, corewlan_records)

    assert len(airport_records) >= 10
    assert len(corewlan_records) >= 20
    assert len(matched["matches"]) >= 10
    assert matched["only_airport"]
