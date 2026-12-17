from __future__ import absolute_import

import json
import os
import shutil
import tempfile
import unittest

from _support import CapturedOutput, Patcher, fixture_path, read_text

from airport_repl import cli


class _FakeRecord(object):
    def __init__(self, data):
        self._data = data
        for key, value in data.items():
            setattr(self, key, value)

    def as_dict(self):
        return dict(self._data)


def _backend_returning(records):
    class _Backend(object):
        def __init__(self, interface_name=None):
            self.interface_name = interface_name

        def scan(self):
            return records

    return _Backend


SYNTHETIC_CAPTURE = fixture_path("captures", "synthetic_replay.json")


class CliTests(unittest.TestCase):
    def setUp(self):
        self.patcher = Patcher()
        self.output = CapturedOutput().start()

    def tearDown(self):
        self.output.stop()
        self.patcher.restore()

    def test_returns_error_code_and_message_on_backend_failure(self):
        class _FailingBackend(object):
            def __init__(self, interface_name=None):
                self.interface_name = interface_name

            def scan(self):
                raise RuntimeError("CoreWLAN unavailable")

        self.patcher.setattr(cli, "CoreWLANBackend", _FailingBackend)

        exit_code = cli.main([])

        self.assertEqual(exit_code, 1)
        self.assertTrue("scan failed:" in self.output.err())

    def test_json_output(self):
        record = _FakeRecord({
            "ssid": "EXAMPLE",
            "bssid": "00:11:22:33:44:55",
            "rssi": -42,
            "channel": 36,
            "ht": "Y",
            "country_code": "US",
            "security": ["WPA2"],
            "raw": {"security_int": 4},
        })
        self.patcher.setattr(cli, "CoreWLANBackend", _backend_returning([record]))

        exit_code = cli.main(["--json"])

        self.assertEqual(exit_code, 0)
        self.assertTrue('"ssid": "EXAMPLE"' in self.output.out())
        self.assertTrue('"security_int": 4' in self.output.out())

    def test_version_string_uses_optionparser_prog_token(self):
        parser = cli.build_parser()
        self.assertTrue("%prog" in parser.version)

    def test_security_debug_output(self):
        record = _FakeRecord({
            "ssid": "EXAMPLE",
            "bssid": "00:11:22:33:44:55",
            "rssi": -42,
            "channel": 36,
            "ht": "Y",
            "country_code": "US",
            "security": ["WPA2"],
            "raw": {
                "security_mode": 3,
                "security_type": 128,
                "phy_mode": 4,
                "security_type_bits": {"hex": "0x0080", "bits_set": [7]},
                "security_airport_label": "WPA2(PSK/AES/AES)",
            },
        })
        self.patcher.setattr(cli, "CoreWLANBackend", _backend_returning([record]))

        exit_code = cli.main(["--security-debug"])

        out = self.output.out()
        self.assertEqual(exit_code, 0)
        self.assertTrue("SECURITY DEBUG" in out)
        self.assertTrue("SECMODE" in out)
        self.assertTrue("128" in out)
        self.assertTrue("WPA2(PSK/AES/AES)" in out)

    def test_non_ascii_ssid_is_written_as_utf8(self):
        record = _FakeRecord({
            "ssid": u"Caf\u00e9",
            "bssid": "02:00:00:00:00:01",
            "rssi": -50,
            "channel": "6",
            "ht": "Y",
            "country_code": "CA",
            "security": [u"NONE"],
            "raw": {},
        })
        self.patcher.setattr(cli, "CoreWLANBackend", _backend_returning([record]))

        exit_code = cli.main([])

        self.assertEqual(exit_code, 0)
        self.assertTrue(u"Caf\u00e9" in self.output.out())


class CliReplayTests(unittest.TestCase):
    def setUp(self):
        self.output = CapturedOutput().start()
        self.tempdir = tempfile.mkdtemp()

    def tearDown(self):
        self.output.stop()
        shutil.rmtree(self.tempdir)

    def test_replay_renders_table_without_corewlan(self):
        exit_code = cli.main(["--replay", SYNTHETIC_CAPTURE])

        lines = self.output.out().splitlines()
        self.assertEqual(exit_code, 0)
        self.assertEqual(
            lines[0],
            "                            SSID BSSID             RSSI CHANNEL "
            "HT CC SECURITY (auth/unicast/group)",
        )
        self.assertEqual(
            lines[1],
            "                        NET_0001 02:00:00:00:00:01 -41  149     "
            "Y  US WPA2(PSK/AES/AES)",
        )
        self.assertEqual(len(lines), 6)

    def test_replay_json_preserves_raw_values(self):
        exit_code = cli.main(["--replay", SYNTHETIC_CAPTURE, "--json"])

        records = json.loads(self.output.out())
        self.assertEqual(exit_code, 0)
        self.assertEqual(records[1]["raw"]["security_type"], 4224)
        self.assertEqual(records[1]["raw"]["security_type_bits"]["bits_set"], [7, 12])
        self.assertEqual(records[0]["raw"]["channel_width"], 2)

    def test_replay_rejects_interface_option(self):
        self.assertRaises(
            SystemExit, cli.main, ["--replay", SYNTHETIC_CAPTURE, "-i", "en0"]
        )

    def test_replay_missing_file_is_a_scan_failure(self):
        missing = os.path.join(self.tempdir, "missing.json")

        exit_code = cli.main(["--replay", missing])

        self.assertEqual(exit_code, 1)
        self.assertTrue("scan failed:" in self.output.err())

    def test_save_capture_round_trips_through_replay(self):
        saved = os.path.join(self.tempdir, "saved.json")

        exit_code = cli.main(["--replay", SYNTHETIC_CAPTURE, "--save-capture", saved])
        first = self.output.out()

        self.assertEqual(exit_code, 0)
        self.assertTrue("unsanitized" in self.output.err())
        self.assertTrue('"kind": "corewlan-scan"' in read_text(saved))

        self.output.stop()
        self.output = CapturedOutput().start()
        cli.main(["--replay", saved])
        self.assertEqual(self.output.out(), first)
