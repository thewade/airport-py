"""Raw CoreWLAN scan captures: save, replay, and sanitize.

A capture stores the values returned by each CWNetwork selector, keyed by the
selector name, so a replayed network can stand in for a live PyObjC object
and drive the same normalization code in corewlan.records_from_networks.

Captures from live scans contain real SSIDs and BSSIDs. Keep them under
captures/private/ and run sanitize_capture before committing anything.
"""

from __future__ import absolute_import

import json
import platform
import sys
import time

from airport_repl.compat import binary_type, text_type, to_text
from airport_repl.corewlan import (
    _call_maybe,
    records_from_networks,
    scan_record_subset,
)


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


def capture_network(network):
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


def build_capture(networks, metadata=None):
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": CAPTURE_KIND,
        "metadata": metadata or {},
        "networks": [capture_network(network) for network in networks],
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


def _pseudonym_ssid(index):
    return u"NET_%04d" % index


def _pseudonym_bssid(index):
    # 02:... is a locally administered unicast prefix, never a real vendor OUI.
    return u"02:00:00:00:%02x:%02x" % ((index >> 8) & 0xFF, index & 0xFF)


def sanitize_capture(capture):
    """Return a copy with SSIDs/BSSIDs replaced by deterministic pseudonyms.

    Names are assigned in order of first appearance, so the same network keeps
    the same pseudonym within one capture. Empty or missing values stay as
    they are because blank SSID/BSSID is itself evidence (hidden networks,
    Location Services restrictions). Flag integers, RSSI, channels and other
    decoding-relevant values are left untouched.
    """
    ssid_names = {}
    bssid_names = {}
    networks = []

    for original in capture["networks"]:
        network = dict(original)
        replacements = []

        ssid = network.get("ssid")
        if ssid:
            if ssid not in ssid_names:
                ssid_names[ssid] = _pseudonym_ssid(len(ssid_names) + 1)
            network["ssid"] = ssid_names[ssid]
            replacements.append((ssid, network["ssid"]))

        bssid = network.get("bssid")
        if bssid:
            key = bssid.lower()
            if key not in bssid_names:
                bssid_names[key] = _pseudonym_bssid(len(bssid_names) + 1)
            network["bssid"] = bssid_names[key]
            replacements.append((bssid, network["bssid"]))
            replacements.append((key, network["bssid"]))

        description = network.get("description")
        if description:
            # Longest first so an SSID that contains another is replaced whole.
            replacements.sort(key=lambda item: -len(item[0]))
            for old, new in replacements:
                description = description.replace(old, new)
            network["description"] = description

        networks.append(network)

    metadata = dict(capture.get("metadata") or {})
    metadata["sanitized"] = True
    result = dict(capture)
    result["metadata"] = metadata
    result["networks"] = networks
    return result
