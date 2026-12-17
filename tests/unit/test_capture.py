from __future__ import absolute_import

import io
import unittest

from _support import fixture_path, read_fixture

from airport_repl import capture
from airport_repl.corewlan import records_from_networks


SYNTHETIC = fixture_path("captures", "synthetic_replay.json")


class _LiveChannel(object):
    def channelNumber(self):
        return 44

    def channelWidth(self):
        return 2

    def channelBand(self):
        return 2


class _LiveNetwork(object):
    """Shape of a PyObjC CWNetwork: zero-argument selector methods."""

    def ssid(self):
        return u"Home Net"

    def bssid(self):
        return "AA:BB:CC:DD:EE:FF"

    def rssiValue(self):
        return -51

    def securityType(self):
        return 128

    def wlanChannel(self):
        return _LiveChannel()

    def __str__(self):
        return (
            "<CWNetwork> [ssid=Home Net, bssid=aa:bb:cc:dd:ee:ff, "
            "security=WPA2 Personal, rssi=-51]"
        )


class CaptureTests(unittest.TestCase):
    def test_capture_network_records_selectors(self):
        data = capture.capture_network(_LiveNetwork())
        self.assertEqual(data["ssid"], u"Home Net")
        self.assertEqual(data["securityType"], 128)
        self.assertEqual(data["securityMode"], None)
        self.assertEqual(data["wlanChannel"]["channelWidth"], 2)
        self.assertTrue("security=WPA2 Personal" in data["description"])

    def test_replay_reproduces_live_normalization(self):
        live = records_from_networks([_LiveNetwork()])
        built = capture.build_capture([_LiveNetwork()], {"interface": "en0"})
        stream = io.StringIO()
        capture.dump_capture(built, _TextAdapter(stream))
        stream.seek(0)
        replayed_capture = capture.load_capture(stream)
        replayed = records_from_networks(
            [capture.ReplayNetwork(item) for item in replayed_capture["networks"]]
        )
        self.assertEqual(replayed[0].as_dict(), live[0].as_dict())

    def test_load_rejects_other_documents(self):
        stream = io.StringIO(u'{"kind": "something-else", "schema_version": 1}')
        self.assertRaises(capture.CaptureError, capture.load_capture, stream)

    def test_load_rejects_unknown_schema(self):
        stream = io.StringIO(
            u'{"kind": "corewlan-scan", "schema_version": 99, "networks": []}'
        )
        self.assertRaises(capture.CaptureError, capture.load_capture, stream)

    def test_synthetic_fixture_is_marked_synthetic(self):
        text = read_fixture("captures", "synthetic_replay.json")
        loaded = capture.load_capture(io.StringIO(text))
        self.assertTrue(loaded["metadata"]["synthetic"])

    def test_replay_backend_reads_fixture(self):
        records = capture.ReplayBackend(SYNTHETIC).scan()
        self.assertEqual(len(records), 5)
        self.assertEqual(records[0].security, ["WPA2(PSK/AES/AES)"])
        self.assertEqual(records[3].bssid, None)
        self.assertEqual(records[3].security, ["WEP"])
        self.assertEqual(records[4].ssid, "")


class SanitizeTests(unittest.TestCase):
    def setUp(self):
        networks = [
            {
                "ssid": u"Home Net",
                "bssid": "AA:BB:CC:DD:EE:FF",
                "securityType": 4224,
                "rssiValue": -51,
                "description": "[ssid=Home Net, bssid=aa:bb:cc:dd:ee:ff, rssi=-51]",
            },
            {"ssid": u"Home", "bssid": "11:22:33:44:55:66", "securityType": 128},
            {"ssid": u"Home Net", "bssid": "aa:bb:cc:dd:ee:ff"},
            {"ssid": u"", "bssid": None},
        ]
        self.original = {
            "schema_version": 1,
            "kind": "corewlan-scan",
            "metadata": {"sanitized": False},
            "networks": networks,
        }
        self.result = capture.sanitize_capture(self.original)

    def test_replaces_identifiers_deterministically(self):
        networks = self.result["networks"]
        self.assertEqual(networks[0]["ssid"], u"NET_0001")
        self.assertEqual(networks[1]["ssid"], u"NET_0002")
        self.assertEqual(networks[2]["ssid"], u"NET_0001")
        self.assertEqual(networks[0]["bssid"], u"02:00:00:00:00:01")
        self.assertEqual(networks[2]["bssid"], u"02:00:00:00:00:01")

    def test_scrubs_description_and_keeps_decoding_fields(self):
        first = self.result["networks"][0]
        self.assertEqual(
            first["description"],
            "[ssid=NET_0001, bssid=02:00:00:00:00:01, rssi=-51]",
        )
        self.assertEqual(first["securityType"], 4224)
        self.assertEqual(first["rssiValue"], -51)

    def test_blank_values_stay_blank_and_metadata_marked(self):
        self.assertEqual(self.result["networks"][3]["ssid"], u"")
        self.assertEqual(self.result["networks"][3]["bssid"], None)
        self.assertTrue(self.result["metadata"]["sanitized"])
        self.assertFalse(self.original["metadata"]["sanitized"])
        self.assertEqual(self.original["networks"][0]["ssid"], u"Home Net")


class _TextAdapter(object):
    """Lets json.dumps output (str on Python 2) be written to io.StringIO."""

    def __init__(self, stream):
        self.stream = stream

    def write(self, data):
        if not isinstance(data, type(u"")):
            data = data.decode("utf-8")
        self.stream.write(data)
