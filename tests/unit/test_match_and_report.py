from __future__ import absolute_import

import unittest

from _support import read_scan_fixture

from airport_repl.match import match_records
from airport_repl.parse import parse_airport_scan, parse_configure_mac_scan
from airport_repl.report import mapping_rows, render_mapping_table


def _sample_match():
    airport_records = parse_airport_scan(
        read_scan_fixture("airport_s_sample_sanitized.txt")
    )
    corewlan_records = parse_configure_mac_scan(
        read_scan_fixture("configure_mac_sample_sanitized.txt")
    )["records"]
    return match_records(airport_records, corewlan_records)


class MatchAndReportTests(unittest.TestCase):
    def test_match_records_prefers_ssid_bssid_then_ssid_only(self):
        matched = _sample_match()
        self.assertEqual(len(matched["matches"]), 4)
        self.assertEqual(len(matched["only_airport"]), 0)
        self.assertEqual(len(matched["only_corewlan"]), 0)

        has_ssid_only = False
        for item in matched["matches"]:
            if item["airport"]["ssid"] == "NET_HIDDEN":
                has_ssid_only = item["match_type"] == "ssid_only"
        self.assertTrue(has_ssid_only)

    def test_mapping_table_contains_expected_columns(self):
        table = render_mapping_table(mapping_rows(_sample_match()))
        self.assertTrue("SSID" in table)
        self.assertTrue("A_RSSI" in table)
        self.assertTrue("C_RSSI" in table)
        self.assertTrue("UNEXPLAINED" in table)
        self.assertTrue("security internals" in table.lower())
