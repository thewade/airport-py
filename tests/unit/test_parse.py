from __future__ import absolute_import

import unittest

from _support import read_scan_fixture

from airport_repl.parse import parse_airport_scan, parse_configure_mac_scan


class ParseTests(unittest.TestCase):
    def test_parse_airport_scan_fixture(self):
        text = read_scan_fixture("airport_s_sample_sanitized.txt")
        records = parse_airport_scan(text)
        self.assertEqual(len(records), 4)
        self.assertEqual(records[0]["ssid"], "NET_ALPHA")
        self.assertEqual(records[0]["bssid"], "00:11:22:33:44:55")
        self.assertEqual(records[0]["rssi"], -41)
        self.assertEqual(records[0]["channel"], "149")
        self.assertEqual(records[0]["security"], "WPA3 Personal")

    def test_parse_configure_mac_fixture_and_warnings(self):
        parsed = parse_configure_mac_scan(
            read_scan_fixture("configure_mac_sample_sanitized.txt")
        )
        records = parsed["records"]
        warnings = parsed["warnings"]
        self.assertEqual(len(records), 4)
        self.assertEqual(records[3]["ssid"], "NET_HIDDEN")
        self.assertEqual(records[3]["bssid"], "")
        self.assertEqual(records[3]["rssi"], -80)
        self.assertTrue(warnings)
        self.assertTrue(warnings[0].startswith("WARNING"))
