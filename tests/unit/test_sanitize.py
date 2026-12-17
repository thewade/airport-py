from __future__ import absolute_import

import os
import unittest

from airport_repl import capture
from airport_repl.corewlan import plain_value
from airport_repl.sanitize import Pseudonymizer, sanitize_airport_text


HEADER = (
    u"                            SSID BSSID             RSSI CHANNEL HT CC "
    u"SECURITY (auth/unicast/group)"
)


class PseudonymizerTests(unittest.TestCase):
    def test_bssid_key_ignores_case_and_dropped_zeros(self):
        names = Pseudonymizer()
        first = names.bssid(u"00:1a:2b:03:04:05")
        self.assertEqual(first, u"02:00:00:00:00:01")
        self.assertEqual(names.bssid(u"0:1A:2B:3:4:5"), u"2:00:00:0:0:1")
        self.assertEqual(names.bssid(u"AA:BB:CC:DD:EE:FF"), u"02:00:00:00:00:02")

    def test_blank_values_pass_through(self):
        names = Pseudonymizer()
        self.assertEqual(names.ssid(u""), u"")
        self.assertEqual(names.bssid(None), None)
        self.assertEqual(names.ssids, {})


class AirportTextTests(unittest.TestCase):
    def test_keeps_columns_and_shares_pseudonyms_with_capture(self):
        names = Pseudonymizer()
        names.ssid(u"Home Net")
        names.bssid(u"aa:bb:cc:dd:ee:ff")
        text = u"\n".join(
            [
                HEADER,
                u"                     Coffee Shop 11:22:33:44:55:66 -60  6       "
                u"Y  US WPA2(PSK/AES/AES)",
                u"                        Home Net aa:bb:cc:dd:ee:ff -41  149     "
                u"Y  US WPA2(PSK/AES/AES)",
                u"",
            ]
        )

        lines = sanitize_airport_text(text, names).split(u"\n")

        self.assertEqual(lines[0], HEADER)
        self.assertEqual(
            lines[1],
            u"                        NET_0002 02:00:00:00:00:02 -60  6       "
            u"Y  US WPA2(PSK/AES/AES)",
        )
        self.assertEqual(
            lines[2],
            u"                        NET_0001 02:00:00:00:00:01 -41  149     "
            u"Y  US WPA2(PSK/AES/AES)",
        )
        self.assertEqual(lines[3], u"")

    def test_line_without_bssid_and_dropped_zero_bssid(self):
        names = Pseudonymizer()
        text = u"\n".join(
            [
                HEADER,
                u"                          Hidden -70  11      Y  -- NONE",
                u"                         Old Net 0:1a:2b:3:4:5 -50  1       "
                u"N  -- WEP",
            ]
        )

        lines = sanitize_airport_text(text, names).split(u"\n")

        self.assertEqual(
            lines[1], u"                        NET_0001 -70  11      Y  -- NONE"
        )
        self.assertEqual(
            lines[2],
            u"                        NET_0002 2:00:00:0:0:1 -50  1       N  -- WEP",
        )

    def test_unrecognised_lines_still_lose_bssids(self):
        names = Pseudonymizer()
        text = u"WARNING: something about aa:bb:cc:dd:ee:ff\n" + HEADER + u"\n"

        result = sanitize_airport_text(text, names)

        self.assertFalse(u"aa:bb:cc:dd:ee:ff" in result)
        self.assertTrue(u"02:00:00:00:00:01" in result)


class SanitizeCaptureExtrasTests(unittest.TestCase):
    def test_drops_private_fields_hostname_and_home(self):
        original = {
            "schema_version": 1,
            "kind": "corewlan-scan",
            "metadata": {
                "hostname": "someones-mac",
                "python_executable": os.path.expanduser("~/venv/bin/python"),
                "private_fields": True,
            },
            "networks": [
                {
                    "ssid": u"Home",
                    "bssid": u"aa:bb:cc:dd:ee:ff",
                    "private": {"scanRecord": {"SSID_STR": u"Home"}},
                }
            ],
        }

        result = capture.sanitize_capture(original)

        self.assertFalse("private" in result["networks"][0])
        self.assertFalse("hostname" in result["metadata"])
        self.assertEqual(result["metadata"]["python_executable"], u"~/venv/bin/python")
        self.assertFalse(result["metadata"]["private_fields"])
        self.assertTrue("private" in original["networks"][0])


class _FakeNSData(object):
    """Shape of a PyObjC NSData proxy that has no buffer interface."""

    def __init__(self, data):
        self._data = data

    def getBytes_length_(self, *args):
        raise NotImplementedError

    def length(self):
        return len(self._data)

    def bytes(self):
        return memoryview(self._data)


class NSDataTests(unittest.TestCase):
    def test_nsdata_becomes_hex(self):
        value = plain_value({"IE": _FakeNSData(b"\x00\x01\xff")})
        self.assertEqual(value, {u"IE": {"nsdata_hex": u"0001ff"}})
