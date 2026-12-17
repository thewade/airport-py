from __future__ import absolute_import

import unittest

from airport_repl.formatter import format_records
from airport_repl.model import NetworkRecord


def _record(**fields):
    values = {
        "ssid": "Example",
        "bssid": "00:11:22:33:44:55",
        "rssi": -42,
        "channel": "36",
        "ht": "Y",
        "country_code": "CA",
        "security": ["WPA2(PSK/AES/AES)"],
    }
    values.update(fields)
    return NetworkRecord(**values)


class FormatterTests(unittest.TestCase):
    def test_header_matches_apple_layout(self):
        header = format_records([]).splitlines()[0]
        self.assertEqual(
            header,
            "                            SSID BSSID             RSSI CHANNEL "
            "HT CC SECURITY (auth/unicast/group)",
        )

    def test_row_alignment(self):
        line = format_records([_record()]).splitlines()[1]
        self.assertEqual(
            line,
            "                         Example 00:11:22:33:44:55 -42  36      "
            "Y  CA WPA2(PSK/AES/AES)",
        )

    def test_deterministic_with_final_newline_and_no_trailing_spaces(self):
        records = [_record(security=["WPA(PSK/TKIP/TKIP)", "WPA2(PSK/AES/TKIP)"])]
        first = format_records(records)
        self.assertEqual(first, format_records(records))
        self.assertTrue(first.endswith("\n"))
        self.assertTrue("WPA(PSK/TKIP/TKIP) WPA2(PSK/AES/TKIP)" in first)
        for line in first.splitlines():
            self.assertEqual(line, line.rstrip())

    def test_hidden_ssid_and_missing_bssid_keep_columns(self):
        output = format_records([_record(ssid="", bssid=None)])
        line = output.splitlines()[1]
        self.assertEqual(line[:33], " " * 33)
        self.assertEqual(line[33:51], " " * 18)
        self.assertEqual(line[51:55], "-42 ")

    def test_unicode_ssid(self):
        output = format_records([_record(ssid=u"Cafe-WiFi-\u03bb")])
        self.assertTrue(u"Cafe-WiFi-\u03bb 00:11" in output)

    def test_long_ssid_is_truncated_to_column_width(self):
        output = format_records([_record(ssid="NET_" + ("A" * 80))])
        line = output.splitlines()[1]
        self.assertEqual(line[:33], "NET_" + ("A" * 28) + " ")
