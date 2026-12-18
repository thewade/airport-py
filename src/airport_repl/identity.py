"""The running interpreter's identity, as macOS Location Services sees it.

On macOS 13+ CoreWLAN withholds SSIDs/BSSIDs unless locationd authorizes the
process, and airportd asks locationd about the *running binary* (by audit
token), not about what the process reports for itself. That lookup succeeds
only when all of these hold (see "Location Services behavior" in README.md):

1. the running binary is an app's main executable
   (X.app/Contents/MacOS/<CFBundleExecutable>);
2. its code signature carries the app's bundle id as signing identifier,
   with Info.plist bound (ad-hoc signing is enough);
3. locationd, which runs as _locationd, can read the app: every directory
   above it must be traversable by other users. Home folders are not.

In-process checks such as NSBundle.mainBundle() are not reliable for this: a
venv symlinked into a bundle reports no bundle yet works, and an unsigned or
unreadable bundle reports one yet cannot work.
"""

from __future__ import absolute_import

import os
import plistlib
import stat
import subprocess
import sys

from airport_repl.compat import to_text

NOT_AN_APP = "not-an-app"
NOT_SIGNED_AS_APP = "not-signed-as-app"
UNREADABLE_BY_LOCATIOND = "unreadable-by-locationd"

_CODESIGN_KEYS = ("Identifier", "Signature", "TeamIdentifier", "Runtime Version")


def parse_codesign_output(text):
    """Summarize `codesign -dv --verbose=4` output into a small dict."""
    summary = {"authorities": [], "flags": None, "plist_bound": None}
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
        elif key == "Info.plist entries":
            summary["plist_bound"] = True
        elif key == "Info.plist" and value == "not bound":
            summary["plist_bound"] = False
    return summary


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


def running_binary():
    """Path of the binary this process is executing, symlinks resolved.

    Framework launchers (bin/python3.x) exec Python.app, so sys.executable is
    not the running binary; proc_pidpath reports what the kernel runs.
    """
    try:
        import ctypes

        libproc = ctypes.CDLL("/usr/lib/libproc.dylib")
        buf = ctypes.create_string_buffer(4096)
        if libproc.proc_pidpath(os.getpid(), buf, 4096) > 0:
            return to_text(buf.value)
    except Exception:
        pass
    return os.path.realpath(sys.executable)


def enclosing_app(binary):
    """Return X.app when binary is X.app/Contents/MacOS/<name>, else None."""
    marker = "/Contents/MacOS/"
    index = binary.rfind(marker)
    if index < 0 or "/" in binary[index + len(marker):]:
        return None
    app = binary[:index]
    if not app.endswith(".app"):
        return None
    return app


def read_info_plist(app):
    """Return the app's Info.plist as a dict, or {} if unreadable.

    plutil normalizes binary plists, which Python 2's plistlib cannot read.
    """
    path = os.path.join(app, "Contents", "Info.plist")
    try:
        process = subprocess.Popen(
            ["/usr/bin/plutil", "-convert", "xml1", "-o", "-", path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        data = process.communicate()[0]
        if process.returncode != 0:
            return {}
        if hasattr(plistlib, "loads"):
            return plistlib.loads(data)
        return plistlib.readPlistFromString(data)
    except Exception:
        return {}


def locationd_blocker(path, stat_func=os.stat):
    """First directory above path that other users cannot traverse, or None."""
    directory = os.path.dirname(path)
    while directory and directory != "/":
        try:
            mode = stat_func(directory).st_mode
        except OSError:
            return directory
        if not mode & stat.S_IXOTH:
            return directory
        directory = os.path.dirname(directory)
    return None


def location_identity(binary=None, codesign=codesign_summary,
                      info_plist=read_info_plist, blocker=locationd_blocker):
    """Check whether macOS can tie the running binary to an app.

    Returns a dict with the binary, app path, bundle id, signing identifier,
    the first unreadable directory and a list of problem codes (empty when
    Location Services can authorize this interpreter).
    """
    if binary is None:
        binary = running_binary()
    result = {
        "binary": binary,
        "app": enclosing_app(binary),
        "bundle_id": None,
        "signing_id": None,
        "plist_bound": None,
        "blocked_at": None,
        "problems": [],
    }
    app = result["app"]
    if app is not None:
        info = info_plist(app)
        if info.get("CFBundleExecutable") == os.path.basename(binary):
            result["bundle_id"] = info.get("CFBundleIdentifier") or None
    if result["bundle_id"] is None:
        result["problems"].append(NOT_AN_APP)

    summary = codesign(binary)
    result["signing_id"] = summary.get("Identifier")
    result["plist_bound"] = summary.get("plist_bound")
    if result["bundle_id"] is not None and "error" not in summary:
        if result["signing_id"] != result["bundle_id"] or not result["plist_bound"]:
            result["problems"].append(NOT_SIGNED_AS_APP)

    result["blocked_at"] = blocker(app or binary)
    if result["blocked_at"] is not None:
        result["problems"].append(UNREADABLE_BY_LOCATIOND)
    return result


def scrub_identity(identity, scrub):
    """Copy of identity with path values passed through scrub()."""
    scrubbed = dict(identity)
    for key in ("binary", "app", "blocked_at"):
        scrubbed[key] = scrub(identity.get(key))
    return scrubbed
