from __future__ import absolute_import

import os

from airport_repl.probe import build_initial_mapping_report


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


def test_probe_mapping_report_has_rows_and_table():
    report = build_initial_mapping_report(
        _read("airport_s_sample_sanitized.txt"),
        _read("configure_mac_sample_sanitized.txt"),
    )

    assert len(report["airport_records"]) == 4
    assert len(report["corewlan_records"]) == 4
    assert len(report["rows"]) == 4
    assert "UNEXPLAINED" in report["table"]
    assert report["corewlan_warnings"]
