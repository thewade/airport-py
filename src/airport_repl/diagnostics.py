"""Location Services diagnostics for the interpreter running airport-scan.

On macOS 13+ (BSSID) and 14+ (SSID), CoreWLAN returns blank values unless
Location Services authorizes the running binary. airportd asks locationd about
that binary, which works only for a readable, properly signed app bundle; see
airport_repl.identity for the three checks.

Signature details are reported for context. A signature type alone does not
decide the outcome: ad-hoc signed Homebrew Python works once authorized,
because it runs as the Python.app bundle (org.python.python).
"""

from __future__ import absolute_import

import platform
import sys

from airport_repl.corewlan import location_gated
from airport_repl.identity import (
    NOT_AN_APP,
    NOT_SIGNED_AS_APP,
    UNREADABLE_BY_LOCATIOND,
    codesign_summary,
    location_identity,
    parse_codesign_output,
)

__all__ = ["blank_scan_warning", "parse_codesign_output", "run", "signature_kind"]

AUTHORIZATION_NAMES = {
    0: "notDetermined",
    1: "restricted",
    2: "denied",
    3: "authorizedAlways",
    4: "authorizedWhenInUse",
}

_FRAMEWORK_HINT = (
    "Use a framework Python that runs as Python.app: the python.org "
    "installer, Homebrew or /usr/bin/python3; with uv, pass "
    "--no-managed-python."
)


def signature_kind(summary):
    if summary.get("Signature") == "adhoc":
        return "ad-hoc"
    if summary.get("authorities"):
        return "signed by %s" % summary["authorities"][0]
    return "unsigned or unknown"


def problem_explanation(identity):
    """One-paragraph reason a grant cannot work, or None if none is known."""
    problems = identity.get("problems") or []
    if NOT_AN_APP in problems:
        return (
            "this Python (%s) is not an app bundle, so macOS cannot grant it "
            "Location Services. %s" % (identity.get("binary"), _FRAMEWORK_HINT)
        )
    if NOT_SIGNED_AS_APP in problems:
        return (
            "this Python runs inside %s, but its code signature (identifier "
            "%s) is not that app's (%s), so macOS ignores the bundle. Sign the "
            "bundle with its bundle id or %s"
            % (
                identity.get("app"),
                identity.get("signing_id"),
                identity.get("bundle_id"),
                _FRAMEWORK_HINT[0].lower() + _FRAMEWORK_HINT[1:],
            )
        )
    if UNREADABLE_BY_LOCATIOND in problems:
        return (
            "this Python's app (%s) is inside %s, which Location Services "
            "cannot read, so a grant would never take effect. Move the "
            "interpreter outside your home folder or %s"
            % (
                identity.get("app") or identity.get("binary"),
                identity.get("blocked_at"),
                _FRAMEWORK_HINT[0].lower() + _FRAMEWORK_HINT[1:],
            )
        )
    return None


def blank_scan_warning(identity, gated):
    """Explain an all-blank scan; identity comes from location_identity()."""
    if not gated:
        return (
            "warning: every SSID and BSSID is blank, but this macOS version "
            "does not normally withhold them; check Wi-Fi.\n"
        )
    reason = problem_explanation(identity)
    if reason:
        return (
            "warning: every SSID and BSSID is blank because %s Run with "
            "--location-diagnostics for details.\n" % reason
        )
    return (
        "warning: every SSID and BSSID is blank; allow Location Services for "
        "%s in System Settings > Privacy & Security > Location Services. Run "
        "with --location-diagnostics for details.\n"
        % (identity.get("bundle_id") or identity.get("binary"))
    )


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


def _wrap(text, indent="  ", width=72):
    lines = []
    line = ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(indent + line)
            line = word
        else:
            line = (line + " " + word).strip()
    if line:
        lines.append(indent + line)
    return "\n".join(lines) + "\n"


def run(scan_networks, write):
    """Print diagnostics; return 0 when the scan exposes BSSIDs, else 2."""
    identity = location_identity()
    problems = identity["problems"]

    mac_version = platform.mac_ver()[0]
    gated = location_gated()
    write("macOS %s: Location Services %s for SSID/BSSID\n\n" % (
        mac_version or "unknown",
        gated and "required" or "not required",
    ))
    write("Interpreter\n")
    write("  sys.executable:   %s\n" % sys.executable)
    write("  running binary:   %s\n" % identity["binary"])
    write("  python version:   %s\n" % sys.version.split()[0])

    write("\nApp identity (what Location Services checks)\n")
    write("  app bundle:       %s\n" % (identity["app"] or "(none)"))
    write("  bundle id:        %s\n" % (identity["bundle_id"] or "(none: not an app)"))
    write("  signed as app:    %s (signing identifier %s, Info.plist %s)\n" % (
        _yes_no(NOT_SIGNED_AS_APP not in problems and NOT_AN_APP not in problems),
        identity["signing_id"],
        identity["plist_bound"] and "bound" or "not bound",
    ))
    if identity["blocked_at"]:
        write("  readable by locationd: no (cannot traverse %s)\n"
              % identity["blocked_at"])
    else:
        write("  readable by locationd: yes\n")

    write("\nCode signature (context only; not decisive by itself)\n")
    summary = codesign_summary(identity["binary"])
    write("  kind: %s\n" % signature_kind(summary))
    write("  team: %s\n" % summary.get("TeamIdentifier", "?"))
    write("  flags: %s\n" % summary.get("flags"))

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
    reason = problem_explanation(identity)
    if reason:
        write(_wrap(reason[0].upper() + reason[1:]))
    elif status in (3, 4):
        write(_wrap(
            "%s is authorized but BSSIDs are still redacted. This has been "
            "seen with Xcode.app's Python. Try the Command Line Tools "
            "(/usr/bin/python3), Homebrew or python.org Python."
            % identity["bundle_id"]
        ))
    else:
        write(_wrap(
            "Grant Location Services to %s: run airport-scan once from "
            "Terminal and allow the prompt, or enable it under System "
            "Settings > Privacy & Security > Location Services."
            % identity["bundle_id"]
        ))
    return 2
