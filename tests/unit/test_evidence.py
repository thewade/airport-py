from __future__ import absolute_import

import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

from _support import (
    ROOT_DIR,
    CapturedOutput,
    Patcher,
    fixture_path,
    read_text,
)

from airport_repl import cli, evidence
from airport_repl.capture import load_capture_file


AIRPORT = "/fake/airport"

AIRPORT_TEXT = (
    b"                            SSID BSSID             RSSI CHANNEL HT CC "
    b"SECURITY (auth/unicast/group)\n"
    b"                        Home Net aa:bb:cc:dd:ee:ff -51  44      Y  CA "
    b"WPA2(PSK/AES/AES)\n"
)


class _Channel(object):
    def channelNumber(self):
        return 44

    def channelWidth(self):
        return 2

    def channelBand(self):
        return 2


class _Network(object):
    def ssid(self):
        return u"Home Net"

    def bssid(self):
        return "aa:bb:cc:dd:ee:ff"

    def rssiValue(self):
        return -51

    def wlanChannel(self):
        return _Channel()

    def scanRecord(self):
        return {"SSID_STR": u"Home Net", "CHANNEL": 44}

    def __str__(self):
        return "<CWNetwork> [ssid=Home Net, bssid=aa:bb:cc:dd:ee:ff, rssi=-51]"


class _Backend(object):
    def __init__(self, interface_name=None):
        self.resolved_interface_name = interface_name or "en0"
        self.location_prompt_note = None

    def scan_networks(self):
        return [_Network()]


class _FailingBackend(object):
    def __init__(self, interface_name=None):
        raise RuntimeError("PyObjC runtime is unavailable")


def _fake_run(airport_status=0):
    calls = []

    def run(argv):
        calls.append(list(argv))
        result = {"argv": list(argv), "returncode": 0, "stderr": b""}
        if argv[0] == AIRPORT:
            result["stdout"] = AIRPORT_TEXT
            result["returncode"] = airport_status
            if airport_status:
                result["stderr"] = b"airport: failed near aa:bb:cc:dd:ee:ff"
        elif argv[0].endswith("sw_vers"):
            result["stdout"] = b"19H2036\n"
        elif argv[0].endswith("sysctl"):
            result["stdout"] = b"MacBookPro14,1\n"
        else:
            result["stdout"] = b"Wi-Fi:\n  Current Network: Home Net\n"
        return result

    run.calls = calls
    return run


def _read_bytes(path):
    handle = open(path, "rb")
    try:
        return handle.read()
    finally:
        handle.close()


def _bundle_text(path):
    parts = []
    for name in sorted(os.listdir(path)):
        parts.append(_read_bytes(os.path.join(path, name)).decode("utf-8"))
    return u"\n".join(parts)


class CollectTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tempdir)

    def collect(self, **kwargs):
        options = {
            "run": _fake_run(),
            "backend_factory": _Backend,
            "find_airport": lambda path: AIRPORT,
        }
        options.update(kwargs)
        return evidence.collect(self.tempdir, **options)

    def metadata(self, result):
        return json.loads(read_text(os.path.join(result.path, "metadata.json")))

    def test_unsanitized_bundle_keeps_everything(self):
        run = _fake_run()
        result = self.collect(run=run, note="baseline")

        self.assertEqual(result.failed_steps, [])
        self.assertEqual(result.network_count, 1)
        self.assertTrue(
            os.path.basename(result.path).startswith("evidence_")
        )
        self.assertEqual(
            sorted(os.listdir(result.path)),
            [
                "airport_repl.txt",
                "airport_s.after.txt",
                "airport_s.before.txt",
                "capture.json",
                "metadata.json",
                "system_profiler_airport.txt",
            ],
        )
        self.assertEqual(
            _read_bytes(os.path.join(result.path, "airport_s.before.txt")),
            AIRPORT_TEXT,
        )
        capture = load_capture_file(os.path.join(result.path, "capture.json"))
        network = capture["networks"][0]
        self.assertEqual(network["ssid"], u"Home Net")
        self.assertEqual(network["private"]["scanRecord"]["SSID_STR"], u"Home Net")
        self.assertTrue(capture["metadata"]["private_fields"])

        metadata = self.metadata(result)
        self.assertEqual(metadata["kind"], "airport-evidence")
        self.assertEqual(metadata["macos_build"], "19H2036")
        self.assertEqual(metadata["hardware_model"], "MacBookPro14,1")
        self.assertEqual(metadata["interface"], "en0")
        self.assertEqual(metadata["note"], "baseline")
        self.assertTrue("hostname" in metadata)
        self.assertEqual(
            [step["name"] for step in metadata["steps"]],
            ["airport_before", "corewlan_scan", "airport_after", "system_profiler"],
        )
        airport_calls = [call for call in run.calls if call[0] == AIRPORT]
        self.assertEqual(airport_calls, [[AIRPORT, "-s"], [AIRPORT, "-s"]])

    def test_rendering_matches_replay_of_the_capture(self):
        result = self.collect()
        output = CapturedOutput().start()
        try:
            cli.main(["--replay", os.path.join(result.path, "capture.json")])
        finally:
            output.stop()
        self.assertEqual(
            output.out(), read_text(os.path.join(result.path, "airport_repl.txt"))
        )

    def test_sanitized_bundle_has_consistent_pseudonyms_and_no_identifiers(self):
        result = self.collect(sanitize=True)

        text = _bundle_text(result.path)
        self.assertFalse(u"Home Net" in text)
        self.assertFalse(u"aa:bb:cc:dd:ee:ff" in text)
        self.assertFalse(os.path.exists(
            os.path.join(result.path, "system_profiler_airport.txt")
        ))
        capture = load_capture_file(os.path.join(result.path, "capture.json"))
        self.assertEqual(capture["networks"][0]["ssid"], u"NET_0001")
        self.assertFalse("private" in capture["networks"][0])
        before = read_text(os.path.join(result.path, "airport_s.before.txt"))
        self.assertTrue(
            u"                        NET_0001 02:00:00:00:00:01 -51" in before
        )
        metadata = self.metadata(result)
        self.assertTrue(metadata["sanitized"])
        self.assertFalse("hostname" in metadata)

    def test_scan_failure_is_recorded_and_other_steps_still_run(self):
        result = self.collect(backend_factory=_FailingBackend)

        self.assertEqual(result.failed_steps, ["corewlan_scan"])
        self.assertEqual(result.network_count, None)
        files = os.listdir(result.path)
        self.assertFalse("capture.json" in files)
        self.assertTrue("airport_s.after.txt" in files)
        errors = read_text(os.path.join(result.path, "errors.txt"))
        self.assertTrue("[corewlan_scan]" in errors)
        self.assertTrue("PyObjC runtime is unavailable" in errors)

    def test_missing_airport_is_skipped_not_failed(self):
        result = self.collect(find_airport=lambda path: None)

        self.assertEqual(result.failed_steps, [])
        statuses = [step["status"] for step in self.metadata(result)["steps"]]
        self.assertEqual(statuses, ["skipped", "ok", "skipped", "ok"])

    def test_airport_failure_keeps_output_and_scrubs_stderr_when_sanitized(self):
        result = self.collect(run=_fake_run(airport_status=1), sanitize=True)

        self.assertEqual(result.failed_steps, ["airport_before", "airport_after"])
        self.assertTrue(
            os.path.exists(os.path.join(result.path, "airport_s.before.txt"))
        )
        self.assertFalse(u"aa:bb:cc:dd:ee:ff" in _bundle_text(result.path))

    def test_archive_and_unique_bundle_names(self):
        first = self.collect(clock=lambda: 1700000000.0, archive=True)
        second = self.collect(clock=lambda: 1700000000.0)

        self.assertNotEqual(first.path, second.path)
        self.assertTrue(second.path.endswith("_2"))
        archive = tarfile.open(first.archive_path, "r:gz")
        try:
            names = archive.getnames()
        finally:
            archive.close()
        base = os.path.basename(first.path)
        self.assertTrue(base + "/capture.json" in names)


class CliEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.patcher = Patcher()
        self.output = CapturedOutput().start()
        self.tempdir = tempfile.mkdtemp()
        original = evidence.collect

        def collect(parent_dir, **kwargs):
            kwargs.setdefault("run", _fake_run())
            kwargs.setdefault("backend_factory", self.backend)
            kwargs.setdefault("find_airport", lambda path: AIRPORT)
            return original(parent_dir, **kwargs)

        self.backend = _Backend
        self.patcher.setattr(evidence, "collect", collect)

    def tearDown(self):
        self.output.stop()
        self.patcher.restore()
        shutil.rmtree(self.tempdir)

    def test_prints_bundle_path_and_exits_zero(self):
        exit_code = cli.main(["--collect-evidence", self.tempdir, "--archive"])

        lines = self.output.out().splitlines()
        self.assertEqual(exit_code, 0)
        self.assertTrue(os.path.isdir(lines[0]))
        self.assertTrue(lines[1].endswith(".tar.gz"))
        err_lines = self.output.err().splitlines()
        self.assertTrue("share it privately" in self.output.err())
        self.assertEqual(err_lines[-1], "Done. Send this file: %s" % lines[1])

    def test_without_archive_names_the_folder(self):
        cli.main(["--collect-evidence", self.tempdir])

        path = self.output.out().splitlines()[0]
        self.assertEqual(
            self.output.err().splitlines()[-1], "Done. Evidence folder: %s" % path
        )

    def test_blank_identifiers_tell_the_user_to_allow_location(self):
        class _BlankNetwork(_Network):
            def ssid(self):
                return None

            def bssid(self):
                return None

        class _BlankBackend(_Backend):
            def scan_networks(self):
                return [_BlankNetwork()]

        self.backend = _BlankBackend

        exit_code = cli.main(["--collect-evidence", self.tempdir])

        self.assertEqual(exit_code, 0)
        self.assertTrue("allow it and run the command again" in self.output.err())

    def test_partial_bundle_exits_three(self):
        self.backend = _FailingBackend

        exit_code = cli.main(["--collect-evidence", self.tempdir, "--sanitize"])

        self.assertEqual(exit_code, cli.EXIT_PARTIAL_EVIDENCE)
        self.assertTrue("corewlan_scan" in self.output.err())
        self.assertTrue("Send it anyway" in self.output.err())

    def test_rejects_invalid_combinations(self):
        for argv in (
            ["--collect-evidence", self.tempdir, "--json"],
            ["--collect-evidence", self.tempdir, "--replay", "x.json"],
            ["--archive"],
            ["--note", "x"],
            ["--sanitize"],
        ):
            self.assertRaises(SystemExit, cli.main, argv)

    def test_save_capture_sanitize(self):
        saved = os.path.join(self.tempdir, "saved.json")
        source = fixture_path("captures", "synthetic_replay.json")

        exit_code = cli.main(
            ["--replay", source, "--save-capture", saved, "--sanitize"]
        )

        self.assertEqual(exit_code, 0)
        self.assertTrue(load_capture_file(saved)["metadata"]["sanitized"])
        self.assertTrue("saved sanitized capture" in self.output.err())


class ZipappTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tempdir)

    def test_built_zipapp_replays_a_capture(self):
        pyz = os.path.join(self.tempdir, "airport-scan.pyz")
        capture = fixture_path("captures", "synthetic_replay.json")
        environment = dict(os.environ)
        environment.pop("PYTHONPATH", None)
        environment["PYTHONDONTWRITEBYTECODE"] = "1"

        build = subprocess.Popen(
            [sys.executable, os.path.join(ROOT_DIR, "tools", "build_pyz.py"), pyz],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=environment,
        )
        build.communicate()
        self.assertEqual(build.returncode, 0)

        # Run from the temp directory so the checkout's sources are not on
        # the path and only the archive can supply airport_repl.
        process = subprocess.Popen(
            [sys.executable, pyz, "--replay", capture],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=self.tempdir,
            env=environment,
        )
        stdout_data, stderr_data = process.communicate()

        self.assertEqual(process.returncode, 0, stderr_data)
        output = CapturedOutput().start()
        try:
            cli.main(["--replay", capture])
        finally:
            output.stop()
        self.assertEqual(
            io.BytesIO(stdout_data).read().decode("utf-8"), output.out()
        )
