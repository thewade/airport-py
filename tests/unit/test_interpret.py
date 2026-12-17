from __future__ import absolute_import

import unittest

from _support import fixture_path

from airport_repl import capture
from airport_repl.interpret import (
    channel_extension,
    channel_label,
    security_label,
)


LOCAL_27 = fixture_path("captures", "local_2026-12-17_27.2.1_sanitized.json")


def _element(akm, unicast, group):
    return {"akm": akm, "unicast": unicast, "group": group}


class SecurityLabelTests(unittest.TestCase):
    def test_wpa2_psk(self):
        label, confidence, evidence = security_label(rsn=_element([2], [4], 4))
        self.assertEqual(label, "WPA2(PSK/AES/AES)")
        self.assertEqual(confidence, "strong")
        self.assertEqual(evidence, "OBS-0003")

    def test_transition_lists_auth_suites_in_element_order(self):
        label, confidence, unused = security_label(rsn=_element([2, 8], [4], 4))
        self.assertEqual(label, "WPA2(PSK,SAE/AES/AES)")
        self.assertEqual(confidence, "strong")

    def test_sae_only_is_tentative(self):
        label, confidence, unused = security_label(rsn=_element([8], [4], 4))
        self.assertEqual(label, "WPA2(SAE/AES/AES)")
        self.assertEqual(confidence, "tentative")

    def test_unknown_suites_stay_visible(self):
        label, confidence, unused = security_label(rsn=_element([8, 24], [9, 4], 4))
        self.assertEqual(label, "WPA2(SAE,24/9,AES/AES)")
        self.assertEqual(confidence, "unknown")

    def test_wpa_and_rsn_elements(self):
        label, confidence, unused = security_label(
            rsn=_element([1], [4, 2], 2), wpa=_element([1], [4, 2], 2)
        )
        self.assertEqual(
            label, "WPA(802.1x/AES,TKIP/TKIP) WPA2(802.1x/AES,TKIP/TKIP)"
        )
        self.assertEqual(confidence, "tentative")

    def test_missing_group_cipher(self):
        label, unused, unused2 = security_label(rsn=_element([2], [4], None))
        self.assertEqual(label, "WPA2(PSK/AES/)")

    def test_no_elements_uses_privacy_bit(self):
        self.assertEqual(security_label(capabilities=0x0421)[0], "NONE")
        self.assertEqual(security_label(capabilities=0x0431)[0], "WEP")

    def test_description_fallback(self):
        self.assertEqual(
            security_label(description_text="WPA2/WPA3 Personal"),
            ("WPA2(PSK,SAE/AES/AES)", "tentative", "OBS-0002"),
        )
        self.assertEqual(
            security_label(description_text="WPA3 Enterprise"),
            ("WPA3 Enterprise", "unknown", "OBS-UNMAPPED"),
        )
        self.assertEqual(security_label(), ("", "unknown", "OBS-UNMAPPED"))


class ChannelLabelTests(unittest.TestCase):
    def test_forty_mhz_with_extension(self):
        self.assertEqual(channel_label(48, 40, "-1"), ("48,-1", "strong", "OBS-0004"))
        self.assertEqual(channel_label(36, 40, "+1")[0], "36,+1")

    def test_forty_mhz_without_extension_is_unknown(self):
        self.assertEqual(channel_label(48, 40, None), ("48", "unknown", "OBS-0004"))

    def test_other_widths_print_primary_channel(self):
        self.assertEqual(channel_label(149, 80)[0], "149")
        self.assertEqual(channel_label(5, 160)[0], "5")
        self.assertEqual(channel_label(11, 20)[0], "11")
        self.assertEqual(channel_label(None, 20)[0], "")

    def test_extension_from_description(self):
        text = "[channelNumber=11(2GHz), channelWidth={40MHz(-1)}], ibss=0]"
        self.assertEqual(channel_extension(text), "-1")
        self.assertEqual(channel_extension("channelWidth={40MHz(+1)}"), "+1")
        self.assertEqual(channel_extension("channelWidth={80MHz}"), None)
        self.assertEqual(channel_extension(None), None)


class LocalCaptureReplayTests(unittest.TestCase):
    """Real macOS 27.2.1 capture (sanitized); see OBS-0003 and OBS-0004."""

    def setUp(self):
        self.records = capture.ReplayBackend(LOCAL_27).scan()

    def _by_bssid(self, bssid):
        for record in self.records:
            if record.bssid == bssid:
                return record
        raise AssertionError("no record for %s" % bssid)

    def test_every_record_has_a_label(self):
        self.assertEqual(len(self.records), 27)
        for record in self.records:
            self.assertEqual(len(record.security), 1)
            self.assertTrue(record.security[0])

    def test_security_classes(self):
        expected = (
            ("02:00:00:00:00:01", "WPA2(PSK,SAE/AES/AES)"),
            ("02:00:00:00:00:02", "WPA2(PSK/AES/AES)"),
            ("02:00:00:00:00:08", "WPA2(SAE/AES/AES)"),
            ("02:00:00:00:00:0b", "WPA2(PSK/AES,TKIP/TKIP)"),
            ("02:00:00:00:00:0c", "WPA2(SAE,24/9,AES/AES)"),
            ("02:00:00:00:00:14", "NONE"),
            (
                "02:00:00:00:00:19",
                "WPA(802.1x/AES,TKIP/TKIP) WPA2(802.1x/AES,TKIP/TKIP)",
            ),
        )
        for bssid, label in expected:
            self.assertEqual(self._by_bssid(bssid).security, [label])

    def test_forty_mhz_channel(self):
        record = self._by_bssid("02:00:00:00:00:14")
        self.assertEqual(record.channel, "11,-1")
        self.assertEqual(record.raw["channel_number"], 11)

    def test_raw_values_preserved(self):
        record = self._by_bssid("02:00:00:00:00:01")
        self.assertEqual(record.raw["security_type"], 4224)
        self.assertEqual(record.raw["rsn"], {"akm": [2, 8], "unicast": [4], "group": 4})
        self.assertEqual(record.raw["scan_record"]["CAPABILITIES"] & 0x10, 0x10)


if __name__ == "__main__":
    unittest.main()
