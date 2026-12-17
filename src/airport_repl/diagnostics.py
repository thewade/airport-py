"""Location Services diagnostics for the interpreter running airport-scan.

On macOS 13+ (BSSID) and 14+ (SSID), CoreWLAN returns blank values unless
locationd can
register the calling process and it holds Location Services authorization.
locationd identifies a process by its app bundle (CFBundleIdentifier); an
interpreter with no bundle (for example uv-managed python-build-standalone)
is keyed only by its executable path and cannot be registered or prompted.

Signature details are reported for context. A signature type alone does not
decide the outcome: ad-hoc signed Homebrew Python works once authorized,
because it runs as the Python.app bundle (org.python.python).
"""

from __future__ import absolute_import

import os
import platform
import subprocess
import sys

from airport_repl.compat import to_text
from airport_repl.corewlan import location_gated

AUTHORIZATION_NAMES = {
    0: "notDetermined",
    1: "restricted",
    2: "denied",
    3: "authorizedAlways",
    4: "authorizedWhenInUse",
}

_CODESIGN_KEYS = ("Identifier", "Signature", "TeamIdentifier", "Runtime Version")


def parse_codesign_output(text):
    """Summarize `codesign -dv --verbose=4` output into a small dict."""
    summary = {"authorities": [], "flags": None}
    for line in to_text(text).splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key == "Authority":
            summary["authorities"].append(value)
        elif key in _CODESIGN_KEYS:
            summary[key] = value
        elif key == "CodeDirectory v" and "flags=" in value:
            summary["flags"] = value.split("flags=", 1)[1].split(" ", 1)[0]
    return summary


def signature_kind(summary):
    if summary.get("Signature") == "adhoc":
        return "ad-hoc"
    if summary.get("authorities"):
        return "signed by %s" % summary["authorities"][0]
    return "unsigned or unknown"


def codesign_summary(path):
    try:
        process = subprocess.Popen(
            ["/usr/bin/codesign", "-dv", "--verbose=4", path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        output = process.communicate()
    except Exception as error:
        return {"error": str(error), "authorities": [], "flags": None}
    return parse_codesign_output(to_text(output[0]) + to_text(output[1]))


def blank_scan_warning(bundle_id, executable, gated):
    """Explain an all-blank scan; bundle_id follows interpreter_bundle_id()."""
    if not gated:
        return (
            "warning: every SSID and BSSID is blank, but this macOS version "
            "does not normally withhold them; check Wi-Fi.\n"
        )
    if bundle_id == "":
        return (
            "warning: every SSID and BSSID is blank because this Python is not "
            "an app bundle (%s), so macOS cannot grant it Location Services. "
            "Use a framework Python (python.org installer, Homebrew or "
            "/usr/bin/python3); with uv, pass --no-managed-python. Run with "
            "--location-diagnostics for details.\n" % executable
        )
    return (
        "warning: every SSID and BSSID is blank; allow Location Services for "
        "%s in System Settings > Privacy & Security > Location Services. Run "
        "with --location-diagnostics for details.\n" % (bundle_id or executable)
    )


def _main_bundle():
    try:
        from Foundation import NSBundle
    except ImportError:
        return None, None
    bundle = NSBundle.mainBundle()
    return bundle.bundleIdentifier(), bundle.executablePath()


def _authorization():
    from airport_repl.corewlan import load_corelocation, spin_run_loop

    core_location = load_corelocation()
    if core_location is None:
        return None, None
    manager = core_location.CLLocationManager.alloc().init()
    enabled = core_location.CLLocationManager.locationServicesEnabled()
    # The real status arrives only after locationd replies on the run loop.
    spin_run_loop(1.0)
    try:
        status = manager.authorizationStatus()
    except Exception:
        status = core_location.CLLocationManager.authorizationStatus()
    return enabled, status


def _yes_no(value):
    if value is None:
        return "unknown"
    if value:
        return "yes"
    return "no"


def run(scan_networks, write):
    """Print diagnostics; return 0 when the scan exposes BSSIDs, else 2."""
    executable = sys.executable
    real_executable = os.path.realpath(executable)
    bundle_id, bundle_executable = _main_bundle()
    if bundle_executable:
        bundle_executable = os.path.realpath(bundle_executable)

    mac_version = platform.mac_ver()[0]
    gated = location_gated()
    write("macOS %s: Location Services %s for SSID/BSSID\n\n" % (
        mac_version or "unknown",
        gated and "required" or "not required",
    ))
    write("Interpreter\n")
    write("  sys.executable:   %s\n" % executable)
    write("  resolved binary:  %s\n" % real_executable)
    write("  python version:   %s\n" % sys.version.split()[0])
    write("  app bundle id:    %s\n" % (bundle_id or "(none: not an app)"))
    if bundle_executable and bundle_executable != real_executable:
        write("  bundle executable: %s\n" % bundle_executable)

    write("\nCode signature (context only; not decisive by itself)\n")
    paths = [real_executable]
    if bundle_executable and bundle_executable != real_executable:
        paths.append(bundle_executable)
    for path in paths:
        summary = codesign_summary(path)
        write("  %s\n" % path)
        write("    kind: %s\n" % signature_kind(summary))
        write("    identifier: %s\n" % summary.get("Identifier", "?"))
        write("    team: %s\n" % summary.get("TeamIdentifier", "?"))
        write("    flags: %s\n" % summary.get("flags"))

    enabled, status = _authorization()
    write("\nLocation Services\n")
    write("  system-wide enabled: %s\n" % _yes_no(enabled))
    write(
        "  authorization:       %s (%s)\n"
        % (AUTHORIZATION_NAMES.get(status, "unknown"), status)
    )

    networks = list(scan_networks() or [])
    with_ssid = 0
    with_bssid = 0
    for network in networks:
        if network.ssid():
            with_ssid += 1
        if network.bssid():
            with_bssid += 1
    write("\nCoreWLAN scan\n")
    write("  networks: %d  with SSID: %d  with BSSID: %d\n"
          % (len(networks), with_ssid, with_bssid))

    write("\nAssessment\n")
    if networks and with_bssid:
        write("  OK: scan results include SSID/BSSID data.\n")
        return 0
    if not networks:
        write("  No networks were returned; check that Wi-Fi is on.\n")
        return 2
    if not gated:
        write("  This macOS does not normally withhold SSID/BSSID; check Wi-Fi.\n")
        return 2
    if not bundle_id:
        write(
            "  This interpreter has no app bundle identity, so macOS cannot\n"
            "  register it for Location Services (uv-managed Pythons behave\n"
            "  this way). Use a framework Python that runs as Python.app:\n"
            "  the python.org installer, Homebrew or /usr/bin/python3. With\n"
            "  uv: uvx --no-managed-python --from <source> airport-scan\n"
        )
    elif status in (3, 4):
        write(
            "  %s is authorized but BSSIDs are still redacted. This happens\n"
            "  when airportd cannot resolve the bundle (seen with Xcode.app's\n"
            "  Python). Try the Command Line Tools or Homebrew Python.\n"
            % bundle_id
        )
    else:
        write(
            "  Grant Location Services to %s: run airport-scan once from\n"
            "  Terminal and allow the prompt, or enable it under System\n"
            "  Settings > Privacy & Security > Location Services.\n" % bundle_id
        )
    return 2
