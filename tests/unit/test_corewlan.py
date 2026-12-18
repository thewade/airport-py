from __future__ import absolute_import

import unittest

from _support import Patcher

from airport_repl import corewlan, identity


class _FakeNetwork(object):
    def __init__(self, ssid=None, bssid=None, rssi=-60, channel=1, security="WPA2"):
        self._ssid = ssid
        self._bssid = bssid
        self._rssi = rssi
        self._channel = channel
        self._security = security

    def ssid(self):
        return self._ssid

    def bssid(self):
        return self._bssid

    def rssiValue(self):
        return self._rssi

    def wlanChannel(self):
        return _FakeChannel(self._channel)

    def countryCode(self):
        return "US"

    def fastestSupportedPHYMode(self):
        return 4

    def security(self):
        return 4

    def noiseMeasurement(self):
        return -90

    def ibss(self):
        return 0

    def __str__(self):
        return "CWNetwork<security=%s, ...>" % self._security


class _FakeChannel(object):
    def __init__(self, channel):
        self._channel = channel

    def channelNumber(self):
        return self._channel


class LocationGateTests(unittest.TestCase):
    def test_gated_from_13(self):
        self.assertTrue(corewlan.location_gated((13, 0)))
        self.assertTrue(corewlan.location_gated((27, 2, 1)))

    def test_not_gated_before_13(self):
        self.assertFalse(corewlan.location_gated((12, 7)))
        self.assertFalse(corewlan.location_gated((10, 15, 8)))

    def test_unknown_version_not_gated(self):
        self.assertFalse(corewlan.location_gated(()))


class LocationPromptHeuristicTests(unittest.TestCase):
    def test_missing_ssid_on_14_plus_prompts(self):
        records = [corewlan.NetworkRecord(ssid="", bssid="")]
        self.assertTrue(corewlan._should_attempt_location_prompt(records, (14, 0)))

    def test_missing_bssid_on_13_plus_prompts(self):
        records = [corewlan.NetworkRecord(ssid="Cafe", bssid="")]
        self.assertTrue(corewlan._should_attempt_location_prompt(records, (13, 0)))

    def test_missing_bssid_on_10_15_does_not_prompt(self):
        records = [corewlan.NetworkRecord(ssid="Cafe", bssid="")]
        self.assertFalse(
            corewlan._should_attempt_location_prompt(records, (10, 15, 8))
        )


class _FakeInterface(object):
    pass


class _FakeCWInterface(object):
    @staticmethod
    def interfaceNames():
        return ["en0"]

    @staticmethod
    def interfaceWithName_(name):
        if name != "en0":
            return None
        return _FakeInterface()


class _FakeFramework(object):
    CWInterface = _FakeCWInterface


class BackendScanTests(unittest.TestCase):
    def setUp(self):
        self.patcher = Patcher()
        self.patcher.setattr(corewlan, "import_corewlan", lambda: _FakeFramework)

    def tearDown(self):
        self.patcher.restore()

    def test_scan_retries_once_after_location_prompt(self):
        scan_calls = {"count": 0}

        def _fake_scan_networks(interface_obj):
            scan_calls["count"] += 1
            if scan_calls["count"] == 1:
                return [_FakeNetwork(ssid="", bssid="")]
            return [_FakeNetwork(ssid="Recovered", bssid="00:11:22:33:44:55")]

        self.patcher.setattr(corewlan, "_scan_networks", _fake_scan_networks)
        self.patcher.setattr(
            corewlan, "_should_attempt_location_prompt", lambda records: True
        )
        self.patcher.setattr(
            identity, "location_identity", lambda: {"problems": []}
        )
        self.patcher.setattr(
            corewlan,
            "_trigger_location_services_prompt",
            lambda timeout_seconds=8: (True, "Location permission request attempted"),
        )

        backend = corewlan.CoreWLANBackend()
        records = backend.scan()

        self.assertEqual(scan_calls["count"], 2)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].ssid, "Recovered")
        self.assertEqual(records[0].raw["location_prompt_attempted"], 1)
        self.assertEqual(backend.resolved_interface_name, "en0")

    def test_scan_skips_prompt_when_identity_cannot_be_authorized(self):
        scan_calls = {"count": 0}

        def _fake_scan_networks(interface_obj):
            scan_calls["count"] += 1
            return [_FakeNetwork(ssid="", bssid="")]

        def _fail_prompt(timeout_seconds=8):
            raise AssertionError("prompt must not be attempted")

        self.patcher.setattr(corewlan, "_scan_networks", _fake_scan_networks)
        self.patcher.setattr(
            corewlan, "_should_attempt_location_prompt", lambda records: True
        )
        self.patcher.setattr(
            identity, "location_identity", lambda: {"problems": ["not-an-app"]}
        )
        self.patcher.setattr(
            corewlan, "_trigger_location_services_prompt", _fail_prompt
        )

        backend = corewlan.CoreWLANBackend()
        records = backend.scan()

        self.assertEqual(scan_calls["count"], 1)
        self.assertNotIn("location_prompt_attempted", records[0].raw)

    def test_unknown_interface_raises(self):
        backend = corewlan.CoreWLANBackend("en9")
        self.assertRaises(corewlan.CoreWLANUnavailable, backend.scan)


class RecordsFromNetworksTests(unittest.TestCase):
    def test_normalizes_fields_and_keeps_raw_values(self):
        records = corewlan.records_from_networks(
            [_FakeNetwork(ssid="Cafe", bssid="02:00:00:00:00:01", channel=36)]
        )
        record = records[0]
        self.assertEqual(record.ssid, "Cafe")
        self.assertEqual(record.channel, "36")
        self.assertEqual(record.raw["channel_number"], 36)
        self.assertEqual(record.ht, "Y")
        self.assertEqual(record.country_code, "US")
        self.assertEqual(record.raw["security_int"], 4)
        self.assertEqual(record.raw["security_text"], "WPA2")
        self.assertEqual(record.raw["noise"], -90)

    def test_empty_scan_returns_no_records(self):
        self.assertEqual(corewlan.records_from_networks(None), [])
        self.assertEqual(corewlan.records_from_networks([]), [])


class _FakeScanRecordNetwork(_FakeNetwork):
    def __init__(self, scan_record, **kwargs):
        _FakeNetwork.__init__(self, **kwargs)
        self._scan_record = scan_record

    def scanRecord(self):
        return self._scan_record


class ScanRecordTests(unittest.TestCase):
    def test_subset_keeps_only_allowlisted_keys(self):
        network = _FakeScanRecordNetwork(
            {
                "RSN_IE": {"IE_KEY_RSN_AUTHSELS": (2,)},
                "CAPABILITIES": 0x411,
                "BSSID": "aa:bb:cc:dd:ee:ff",
                "IE": b"raw bytes with an SSID",
            }
        )
        subset = corewlan.scan_record_subset(network)
        self.assertEqual(
            subset, {"RSN_IE": {"IE_KEY_RSN_AUTHSELS": [2]}, "CAPABILITIES": 0x411}
        )

    def test_missing_scan_record_selector(self):
        self.assertEqual(corewlan.scan_record_subset(_FakeNetwork()), None)

    def test_security_elements(self):
        rsn, wpa = corewlan.security_elements(
            {
                "RSN_IE": {
                    "IE_KEY_RSN_AUTHSELS": [2, 8],
                    "IE_KEY_RSN_UCIPHERS": [4],
                    "IE_KEY_RSN_MCIPHER": 4,
                }
            }
        )
        self.assertEqual(rsn, {"akm": [2, 8], "unicast": [4], "group": 4})
        self.assertEqual(wpa, None)

    def test_record_uses_rsn_element_over_description(self):
        network = _FakeScanRecordNetwork(
            {
                "RSN_IE": {
                    "IE_KEY_RSN_AUTHSELS": [2, 8],
                    "IE_KEY_RSN_UCIPHERS": [4],
                    "IE_KEY_RSN_MCIPHER": 4,
                },
                "CAPABILITIES": 0x1411,
            },
            security="WPA2 Personal",
        )
        record = corewlan.records_from_networks([network])[0]
        self.assertEqual(record.security, ["WPA2(PSK,SAE/AES/AES)"])
        self.assertEqual(record.raw["security_label_evidence_id"], "OBS-0003")

    def test_record_without_scan_record_falls_back_to_description(self):
        record = corewlan.records_from_networks(
            [_FakeNetwork(security="WPA2 Personal")]
        )[0]
        self.assertEqual(record.security, ["WPA2(PSK/AES/AES)"])
        self.assertEqual(record.raw["security_label_confidence"], "tentative")


class SecurityTypeDecodeTests(unittest.TestCase):
    def test_transition_value_decodes_both_bits(self):
        decoded = corewlan._decode_security_type(0x1080)
        self.assertEqual(decoded["labels"], ["wpa2-personal", "wpa3-personal"])
        self.assertEqual(decoded["unknown_bits"], 0)

    def test_unknown_bits_are_kept(self):
        decoded = corewlan._decode_security_type(0x8080)
        self.assertEqual(decoded["unknown_bits"], 0x8000)

    def test_missing_value(self):
        self.assertEqual(corewlan._decode_security_type(None), None)
