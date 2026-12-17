"""Raw CoreWLAN scan captures: save, replay, and sanitize.

A capture stores the values returned by each CWNetwork selector, keyed by the
selector name, so a replayed network can stand in for a live PyObjC object
and drive the same normalization code in corewlan.records_from_networks.

Captures from live scans contain real SSIDs and BSSIDs. Keep them under
captures/private/ and run sanitize_capture before committing anything.

A capture built with private_fields=True also keeps, per network, the whole
scanRecord and the raw information elements under "private". Those identify
networks (SSID and BSSID elements, location-revealing IEs), so sanitizing
removes "private" entirely rather than trying to rewrite it.
"""

from __future__ import absolute_import

import json
import os
import platform
import sys
import time

from airport_repl.compat import binary_type, text_type, to_text
from airport_repl.corewlan import (
    _call_maybe,
    plain_value,
    records_from_networks,
    scan_record_subset,
)
from airport_repl.sanitize import Pseudonymizer


SCHEMA_VERSION = 1
CAPTURE_KIND = "corewlan-scan"

# Zero-argument CWNetwork selectors recorded for every network. Read-only
# properties only; see instructions.md section 4 (probe.py rules).
NETWORK_SELECTORS = (
    "ssid",
    "bssid",
    "rssiValue",
    "noiseMeasurement",
    "countryCode",
    "fastestSupportedPHYMode",
    "phyMode",
    "security",
    "securityType",
    "securityMode",
    "ibss",
    "beaconInterval",
)

# Raw information-element selectors: informationElementData is public from
# macOS 10.7, ieData is its 10.6 spelling. Recorded only as private fields.
IE_DATA_SELECTORS = (
    "informationElementData",
    "ieData",
)

PRIVATE_KEY = "private"

CHANNEL_SELECTORS = (
    "channelNumber",
    "channelWidth",
    "channelBand",
)

try:
    _INTEGER_TYPES = (int, long)  # noqa: F821 - Python 2 only
except NameError:
    _INTEGER_TYPES = (int,)


class CaptureError(ValueError):
    pass


def _plain(value):
    """Convert PyObjC bridge values into JSON-safe builtins."""
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, _INTEGER_TYPES):
        return int(value)
    if isinstance(value, float):
        return value
    if isinstance(value, (text_type, binary_type)):
        return to_text(value)
    try:
        return int(value)
    except Exception:
        return to_text(value)


def private_fields(network):
    """Whole scanRecord and raw IEs for one CWNetwork. Identifying."""
    data = {"scanRecord": plain_value(_call_maybe(network, "scanRecord"))}
    for name in IE_DATA_SELECTORS:
        data[name] = plain_value(_call_maybe(network, name))
    return data


def capture_network(network, include_private=False):
    """Return a JSON-safe dict of raw selector values for one CWNetwork."""
    data = {}
    for name in NETWORK_SELECTORS:
        data[name] = _plain(_call_maybe(network, name))

    channel = _call_maybe(network, "wlanChannel")
    if channel is None:
        data["wlanChannel"] = None
    else:
        channel_data = {}
        for name in CHANNEL_SELECTORS:
            channel_data[name] = _plain(_call_maybe(channel, name))
        data["wlanChannel"] = channel_data

    # Allowlisted, non-identifying scanRecord keys only (corewlan.SCAN_RECORD_KEYS).
    data["scanRecord"] = scan_record_subset(network)

    try:
        data["description"] = to_text(str(network))
    except Exception:
        data["description"] = None

    if include_private:
        data[PRIVATE_KEY] = private_fields(network)
    return data


def _pyobjc_version():
    try:
        import objc

        return to_text(getattr(objc, "__version__", None))
    except Exception:
        return None


def environment_metadata(interface_name=None):
    return {
        "captured_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "macos_version": platform.mac_ver()[0] or None,
        "machine": platform.machine() or None,
        "python_version": platform.python_version(),
        "pyobjc_version": _pyobjc_version(),
        "interface": interface_name,
        "sanitized": False,
        "synthetic": False,
    }


def build_capture(networks, metadata=None, include_private=False):
    metadata = dict(metadata or {})
    metadata["private_fields"] = bool(include_private)
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": CAPTURE_KIND,
        "metadata": metadata,
        "networks": [
            capture_network(network, include_private) for network in networks
        ],
    }


def dump_capture(capture, stream):
    stream.write(json.dumps(
        capture, indent=2, sort_keys=True, separators=(",", ": ")
    ))
    stream.write("\n")


def load_capture(stream):
    capture = json.loads(stream.read())
    if not isinstance(capture, dict) or capture.get("kind") != CAPTURE_KIND:
        raise CaptureError("not a %s capture" % CAPTURE_KIND)
    version = capture.get("schema_version")
    if version != SCHEMA_VERSION:
        raise CaptureError("unsupported capture schema_version: %r" % (version,))
    if not isinstance(capture.get("networks"), list):
        raise CaptureError("capture has no networks list")
    return capture


def load_capture_file(path):
    handle = open(path, "r")
    try:
        return load_capture(handle)
    finally:
        handle.close()


class _ReplaySelectors(object):
    """Expose captured selector values as zero-argument methods.

    Selectors missing from the capture raise AttributeError, which
    corewlan._call_maybe treats as unavailable, just like a live object
    lacking that selector on an older macOS.
    """

    def __init__(self, data):
        self._data = data

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        data = self.__dict__.get("_data") or {}
        if name not in data:
            raise AttributeError(name)
        value = self._wrap(name, data[name])
        return lambda: value

    def _wrap(self, name, value):
        return value


class ReplayChannel(_ReplaySelectors):
    pass


class ReplayNetwork(_ReplaySelectors):
    def _wrap(self, name, value):
        if name == "wlanChannel" and value is not None:
            return ReplayChannel(value)
        return value

    def __str__(self):
        description = self._data.get("description")
        if description is None:
            return "<ReplayNetwork>"
        if sys.version_info[0] == 2 and isinstance(description, text_type):
            return description.encode("utf-8")
        return description


class ReplayBackend(object):
    """Backend with the CoreWLANBackend interface, fed from a capture file."""

    def __init__(self, path):
        self.path = path
        self.capture = load_capture_file(path)
        self.resolved_interface_name = self.capture["metadata"].get("interface")

    def scan_networks(self):
        return [ReplayNetwork(item) for item in self.capture["networks"]]

    def scan(self):
        return records_from_networks(self.scan_networks())


def scrub_home(text):
    """Replace the user's home directory in a path with ~."""
    if not text:
        return text
    home = os.path.expanduser("~")
    if not home or home == "~" or home == "/":
        return text
    return to_text(text).replace(to_text(home), u"~")


def sanitize_capture(capture, pseudonymizer=None):
    """Return a copy with SSIDs/BSSIDs replaced by deterministic pseudonyms.

    Names are assigned in order of first appearance, so the same network keeps
    the same pseudonym within one capture. Pass a shared Pseudonymizer to keep
    pseudonyms consistent with other files sanitized alongside the capture.
    Empty or missing values stay as they are because blank SSID/BSSID is
    itself evidence (hidden networks, Location Services restrictions). Flag
    integers, RSSI, channels and other decoding-relevant values are left
    untouched. Private fields (whole scanRecord, raw IEs), the host name and
    the home directory in paths are removed.
    """
    if pseudonymizer is None:
        pseudonymizer = Pseudonymizer()
    networks = []

    for original in capture["networks"]:
        network = dict(original)
        network.pop(PRIVATE_KEY, None)
        replacements = []

        ssid = network.get("ssid")
        if ssid:
            network["ssid"] = pseudonymizer.ssid(ssid)
            replacements.append((ssid, network["ssid"]))

        bssid = network.get("bssid")
        if bssid:
            network["bssid"] = pseudonymizer.bssid(bssid)

        description = network.get("description")
        if description:
            # Longest first so an SSID that contains another is replaced whole.
            replacements.sort(key=lambda item: -len(item[0]))
            for old, new in replacements:
                description = description.replace(old, new)
            network["description"] = pseudonymizer.scrub_bssids(description)

        networks.append(network)

    metadata = dict(capture.get("metadata") or {})
    metadata.pop("hostname", None)
    for key in list(metadata.keys()):
        if isinstance(metadata[key], (text_type, binary_type)):
            metadata[key] = scrub_home(metadata[key])
    metadata["sanitized"] = True
    metadata["private_fields"] = False
    result = dict(capture)
    result["metadata"] = metadata
    result["networks"] = networks
    return result
