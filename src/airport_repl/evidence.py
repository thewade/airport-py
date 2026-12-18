"""Collect an evidence bundle on one Mac for later offline analysis.

A bundle is a directory holding, from one run:

- capture.json: the raw CoreWLAN capture (replayable with --replay);
- airport_s.before.txt / airport_s.after.txt: Apple ``airport -s`` output
  taken immediately before and after the CoreWLAN scan, when the Apple
  command exists. Comparing the two shows whether networks changed during
  the capture;
- airport_repl.txt: this project's rendering of capture.json;
- system_profiler_airport.txt: Wi-Fi hardware and firmware details
  (unsanitized bundles only; it lists network names);
- metadata.json: host, interpreter and per-step status, timing and errors;
- errors.txt: tracebacks and command failures, when there were any.

A failed step is evidence too (missing PyObjC, a changed selector), so it
is recorded and collection carries on.

Unsanitized bundles contain real SSIDs and BSSIDs, and the capture keeps the
whole scanRecord and raw information elements. With sanitize=True, SSIDs and
BSSIDs get the same pseudonyms in every file, and identifying extras are
left out.
"""

from __future__ import absolute_import

import io
import json
import os
import platform
import subprocess
import sys
import tarfile
import time
import traceback

from airport_repl import __version__
from airport_repl.capture import (
    ReplayNetwork,
    build_capture,
    dump_capture,
    environment_metadata,
    sanitize_capture,
    scrub_home,
)
from airport_repl.compat import binary_type, to_text
from airport_repl.corewlan import (
    CoreWLANBackend,
    interpreter_bundle_id,
    location_gated,
    records_from_networks,
)
from airport_repl.formatter import format_records
from airport_repl.sanitize import Pseudonymizer, sanitize_airport_text
from airport_repl.system_airport import find_airport_executable


EVIDENCE_KIND = "airport-evidence"
EVIDENCE_SCHEMA_VERSION = 1

AIRPORT_BEFORE = "airport_s.before.txt"
AIRPORT_AFTER = "airport_s.after.txt"
CAPTURE_FILE = "capture.json"
RENDERED_FILE = "airport_repl.txt"
PROFILER_FILE = "system_profiler_airport.txt"
METADATA_FILE = "metadata.json"
ERRORS_FILE = "errors.txt"


def _utc_stamp(seconds, compact=False):
    whole = int(seconds)
    millis = int((seconds - whole) * 1000)
    if compact:
        return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(whole))
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(whole)) + (
        ".%03dZ" % millis
    )


def run_command(argv):
    """Run a command; never raise. Returns stdout/stderr bytes and status."""
    result = {"argv": list(argv), "returncode": None, "stdout": b"", "stderr": b""}
    try:
        process = subprocess.Popen(
            argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        stdout_data, stderr_data = process.communicate()
    except Exception as error:
        result["error"] = "%s: %s" % (error.__class__.__name__, error)
        return result
    result["returncode"] = process.returncode
    result["stdout"] = stdout_data or b""
    result["stderr"] = stderr_data or b""
    return result


def _command_text(run, argv):
    result = run(argv)
    if result.get("returncode") != 0:
        return None
    text = to_text(result.get("stdout") or b"").strip()
    return text or None


class EvidenceResult(object):
    def __init__(self, path):
        self.path = path
        self.archive_path = None
        self.failed_steps = []
        self.network_count = None
        self.sanitized = False
        # True when networks were found but every SSID and BSSID was blank
        # (usually Location Services withholding them).
        self.identifiers_blank = False


class _Collector(object):
    def __init__(self, run, clock, backend_factory):
        self.run = run
        self.clock = clock
        self.backend_factory = backend_factory
        self.steps = []
        self.errors = []

    def _step(self, name):
        step = {"name": name, "started_utc": _utc_stamp(self.clock())}
        step["_start"] = self.clock()
        self.steps.append(step)
        return step

    def _finish(self, step, status, error=None):
        step["seconds"] = round(self.clock() - step.pop("_start"), 3)
        step["status"] = status
        if error:
            step["error"] = error
            self.errors.append("[%s]\n%s" % (step["name"], error.rstrip()))

    def run_airport(self, name, executable):
        step = self._step(name)
        if executable is None:
            self._finish(step, "skipped")
            step["reason"] = "Apple airport executable not found"
            return None
        result = self.run([executable, "-s"])
        step["argv"] = result["argv"]
        step["returncode"] = result["returncode"]
        step["stderr"] = to_text(result.get("stderr") or b"")
        if result.get("error"):
            self._finish(step, "failed", result["error"])
            return None
        if result["returncode"] != 0:
            self._finish(
                step,
                "failed",
                "exit status %s\n%s" % (result["returncode"], step["stderr"]),
            )
        else:
            self._finish(step, "ok")
        return result["stdout"]

    def scan(self, interface_name, include_private):
        step = self._step("corewlan_scan")
        try:
            backend = self.backend_factory(interface_name)
            networks = backend.scan_networks()
            step["network_count"] = len(networks)
            interface = getattr(backend, "resolved_interface_name", None)
            prompt_note = getattr(backend, "location_prompt_note", None)
            if prompt_note is not None:
                step["location_prompt_note"] = prompt_note
            capture = build_capture(
                networks,
                environment_metadata(interface),
                include_private=include_private,
            )
        except Exception:
            self._finish(step, "failed", traceback.format_exc())
            return None
        self._finish(step, "ok")
        return capture

    def system_profiler(self):
        step = self._step("system_profiler")
        result = self.run(["/usr/sbin/system_profiler", "SPAirPortDataType"])
        step["returncode"] = result["returncode"]
        if result.get("error") or result["returncode"] != 0:
            self._finish(
                step,
                "failed",
                result.get("error")
                or "exit status %s\n%s"
                % (result["returncode"], to_text(result.get("stderr") or b"")),
            )
            return None
        self._finish(step, "ok")
        return result["stdout"]


def _location_identity(sanitize):
    from airport_repl.identity import location_identity, scrub_identity

    try:
        identity = location_identity()
    except Exception as error:
        return {"error": str(error)}
    if sanitize:
        return scrub_identity(identity, scrub_home)
    return identity


def _host_metadata(run, sanitize, note, airport_executable):
    metadata = {
        "kind": EVIDENCE_KIND,
        "schema_version": EVIDENCE_SCHEMA_VERSION,
        "collector_version": __version__,
        "macos_version": platform.mac_ver()[0] or None,
        "macos_build": _command_text(run, ["/usr/bin/sw_vers", "-buildVersion"]),
        "hardware_model": _command_text(run, ["/usr/sbin/sysctl", "-n", "hw.model"]),
        "machine": platform.machine() or None,
        "kernel_release": platform.release() or None,
        "python_version": platform.python_version(),
        "python_executable": (
            scrub_home(sys.executable) if sanitize else sys.executable
        ),
        "interpreter_bundle_id": interpreter_bundle_id(),
        "location_identity": _location_identity(sanitize),
        "location_gated": location_gated(),
        "airport_executable": airport_executable,
        "sanitized": bool(sanitize),
        "note": note,
    }
    if not sanitize:
        metadata["hostname"] = platform.node() or None
    return metadata


def _bundle_dir(parent, metadata, now):
    name = "evidence_%s_%s_%s" % (
        metadata.get("macos_version") or "unknown",
        metadata.get("macos_build") or "unknown",
        _utc_stamp(now, compact=True),
    )
    path = os.path.join(parent, name)
    candidate = path
    suffix = 2
    while os.path.exists(candidate):
        candidate = "%s_%d" % (path, suffix)
        suffix += 1
    os.makedirs(candidate)
    return candidate


def _write_bytes(path, data):
    handle = open(path, "wb")
    try:
        handle.write(data)
    finally:
        handle.close()


def _write_text(path, text):
    handle = io.open(path, "w", encoding="utf-8", newline="")
    try:
        handle.write(to_text(text))
    finally:
        handle.close()


def _write_airport_output(path, data, pseudonymizer):
    if pseudonymizer is None:
        # Byte-exact: invalid UTF-8 in an SSID is evidence of its own.
        if not isinstance(data, binary_type):
            data = to_text(data).encode("utf-8")
        _write_bytes(path, data)
        return
    _write_text(path, sanitize_airport_text(to_text(data), pseudonymizer))


def _identifiers_blank(capture):
    networks = capture["networks"]
    if not networks:
        return False
    for network in networks:
        if network.get("ssid") or network.get("bssid"):
            return False
    return True


def _render(capture):
    networks = [ReplayNetwork(item) for item in capture["networks"]]
    return format_records(records_from_networks(networks))


def _archive(path):
    archive_path = path + ".tar.gz"
    archive = tarfile.open(archive_path, "w:gz")
    try:
        archive.add(path, arcname=os.path.basename(path))
    finally:
        archive.close()
    return archive_path


def collect(
    parent_dir,
    interface_name=None,
    sanitize=False,
    note=None,
    airport_path=None,
    archive=False,
    run=run_command,
    clock=time.time,
    backend_factory=CoreWLANBackend,
    find_airport=find_airport_executable,
):
    """Collect one evidence bundle under parent_dir and return EvidenceResult."""
    collector = _Collector(run, clock, backend_factory)
    started = clock()
    airport_executable = find_airport(airport_path)
    metadata = _host_metadata(run, sanitize, note, airport_executable)
    metadata["started_utc"] = _utc_stamp(started)

    # Apple, CoreWLAN, Apple again, back to back, before anything slow.
    before = collector.run_airport("airport_before", airport_executable)
    capture = collector.scan(interface_name, include_private=not sanitize)
    after = collector.run_airport("airport_after", airport_executable)
    profiler = None if sanitize else collector.system_profiler()

    identifiers_blank = capture is not None and _identifiers_blank(capture)

    pseudonymizer = None
    if sanitize:
        pseudonymizer = Pseudonymizer()
        if capture is not None:
            capture = sanitize_capture(capture, pseudonymizer)

    path = _bundle_dir(parent_dir, metadata, started)
    result = EvidenceResult(path)
    result.sanitized = bool(sanitize)
    result.identifiers_blank = identifiers_blank
    files = []

    if capture is not None:
        handle = open(os.path.join(path, CAPTURE_FILE), "w")
        try:
            dump_capture(capture, handle)
        finally:
            handle.close()
        files.append(CAPTURE_FILE)
        result.network_count = len(capture["networks"])
        metadata["interface"] = capture["metadata"].get("interface")
        metadata["pyobjc_version"] = capture["metadata"].get("pyobjc_version")
        _write_text(os.path.join(path, RENDERED_FILE), _render(capture))
        files.append(RENDERED_FILE)

    for name, data in ((AIRPORT_BEFORE, before), (AIRPORT_AFTER, after)):
        if data is not None:
            _write_airport_output(os.path.join(path, name), data, pseudonymizer)
            files.append(name)

    if profiler is not None:
        _write_bytes(os.path.join(path, PROFILER_FILE), profiler)
        files.append(PROFILER_FILE)

    if collector.errors:
        errors = u"\n\n".join(to_text(item) for item in collector.errors) + u"\n"
        if pseudonymizer is not None:
            errors = pseudonymizer.scrub_bssids(scrub_home(errors))
        _write_text(os.path.join(path, ERRORS_FILE), errors)
        files.append(ERRORS_FILE)

    steps = collector.steps
    if pseudonymizer is not None:
        for step in steps:
            for key in ("error", "stderr"):
                if step.get(key):
                    step[key] = pseudonymizer.scrub_bssids(scrub_home(step[key]))

    metadata["finished_utc"] = _utc_stamp(clock())
    metadata["steps"] = steps
    metadata["files"] = sorted(files + [METADATA_FILE])
    _write_text(
        os.path.join(path, METADATA_FILE),
        json.dumps(metadata, indent=2, sort_keys=True, separators=(",", ": "))
        + "\n",
    )

    result.failed_steps = [
        step["name"] for step in steps if step.get("status") == "failed"
    ]
    if archive:
        result.archive_path = _archive(path)
    return result
