"""PyObjC/CoreWLAN acquisition boundary.

Keep selector/version compatibility in this module and preserve every raw
field used by research.
"""

from __future__ import absolute_import

import binascii
import platform
import re
import sys
import time

from airport_repl.compat import binary_type, text_type, to_text
from airport_repl.flags import (
    SECURITY_TYPE_RULES,
    bit_observation,
    decode_bitfield,
    rules_mask,
)
from airport_repl.interpret import (
    CHANNEL_WIDTH_MHZ,
    channel_extension,
    channel_label,
    security_label,
)
from airport_repl.model import NetworkRecord


# scanRecord keys kept in records and captures. scanRecord is a private
# CWNetwork selector; everything else in it (raw IEs, BSSID, interworking
# and country elements) can identify a network or place, so only these
# non-identifying keys are ever copied. See OBS-0003 and OBS-0004.
SCAN_RECORD_KEYS = (
    "RSN_IE",
    "WPA_IE",
    "CAPABILITIES",
    "CHANNEL",
    "CHANNEL_FLAGS",
    "PHY_MODE",
)

try:
    _INTEGER_TYPES = (int, long)  # noqa: F821 - Python 2 only
except NameError:
    _INTEGER_TYPES = (int,)


class CoreWLANUnavailable(RuntimeError):
    pass


class ScanNotIntegrated(NotImplementedError):
    pass


def import_corewlan():
    if sys.version_info[0] == 2:
        try:
            import objc
        except ImportError as error:
            raise CoreWLANUnavailable(
                "PyObjC runtime is unavailable: %s" % (error,)
            )

        module_globals = {}
        try:
            objc.loadBundle(
                "CoreWLAN",
                bundle_path="/System/Library/Frameworks/CoreWLAN.framework",
                module_globals=module_globals,
            )
        except Exception as error:
            raise CoreWLANUnavailable(
                "CoreWLAN framework load failed: %s" % (error,)
            )
        if "CWInterface" not in module_globals:
            raise CoreWLANUnavailable("CoreWLAN did not expose CWInterface")
        return module_globals

    try:
        import CoreWLAN
    except ImportError as error:
        raise CoreWLANUnavailable(
            "CoreWLAN PyObjC bindings are unavailable: %s" % (error,)
        )
    return CoreWLAN


def _call_maybe(obj, name):
    if obj is None:
        return None
    try:
        value = getattr(obj, name)
    except Exception:
        return None
    try:
        if callable(value):
            return value()
    except Exception:
        return None
    return value


def _scan_networks(interface_obj):
    result = interface_obj.scanForNetworksWithName_error_(None, None)
    if isinstance(result, tuple):
        return result[0]
    return result


def _network_security_text(network_obj):
    representation = str(network_obj)
    match = re.search("security=(.*?),", representation)
    if match:
        return match.group(1)
    return None


def _is_nsdata(value):
    return (
        not isinstance(value, (text_type, binary_type))
        and hasattr(value, "getBytes_length_")
        and hasattr(value, "length")
    )


def nsdata_bytes(value):
    """Return the bytes held by an NSData proxy, or None if unreadable.

    The access path differs between PyObjC generations, so try each.
    """
    attempts = (
        lambda: memoryview(value).tobytes(),
        lambda: value.bytes().tobytes(),
        lambda: binary_type(buffer(value)),  # noqa: F821 - Python 2 only
        lambda: binary_type(value.bytes()[: value.length()]),
    )
    for attempt in attempts:
        try:
            data = attempt()
        except Exception:
            continue
        if isinstance(data, binary_type):
            return data
    return None


def plain_value(value):
    """Convert PyObjC values (NSDictionary, NSArray, NSNumber, NSData) to builtins.

    NSData becomes {"nsdata_hex": "..."} so raw bytes survive JSON; its
    description is truncated on newer macOS and would lose data.
    """
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, _INTEGER_TYPES):
        return int(value)
    if isinstance(value, float):
        return value
    if isinstance(value, (text_type, binary_type)):
        return to_text(value)
    if _is_nsdata(value):
        data = nsdata_bytes(value)
        if data is None:
            return {"nsdata_description": to_text(text_type(value))}
        return {"nsdata_hex": to_text(binascii.hexlify(data))}
    if hasattr(value, "keys"):
        result = {}
        for key in value.keys():
            result[to_text(key)] = plain_value(value[key])
        return result
    if isinstance(value, (list, tuple)) or hasattr(value, "__iter__"):
        return [plain_value(item) for item in value]
    try:
        return int(value)
    except Exception:
        return to_text(value)


def scan_record_subset(network_obj):
    """Return the allowlisted scanRecord keys as builtins, or None."""
    record = _call_maybe(network_obj, "scanRecord")
    if record is None:
        return None
    subset = {}
    for key in SCAN_RECORD_KEYS:
        try:
            value = record.get(key)
        except Exception:
            value = None
        if value is not None:
            subset[key] = plain_value(value)
    return subset


def _int_list(values):
    result = []
    for value in values or []:
        try:
            result.append(int(value))
        except Exception:
            pass
    return result


def _int_or_none(value):
    if value is None:
        return None
    try:
        return int(value)
    except Exception:
        return None


def _decode_security_type(security_type):
    value = _int_or_none(security_type)
    if value is None:
        return None
    return decode_bitfield(value, SECURITY_TYPE_RULES, width=16).as_dict()


def security_elements(scan_record):
    """Return (rsn, wpa) dicts of akm/unicast/group suites from a subset."""
    if scan_record is None:
        return (None, None)
    elements = []
    for key, prefix in (("RSN_IE", "IE_KEY_RSN_"), ("WPA_IE", "IE_KEY_WPA_")):
        data = scan_record.get(key)
        if not data:
            elements.append(None)
            continue
        elements.append(
            {
                "akm": _int_list(data.get(prefix + "AUTHSELS")),
                "unicast": _int_list(data.get(prefix + "UCIPHERS")),
                "group": _int_or_none(data.get(prefix + "MCIPHER")),
            }
        )
    return (elements[0], elements[1])


def _country_code(network_obj):
    country = _call_maybe(network_obj, "countryCode")
    if country is None:
        return "--"
    return country


def _ht_flag(network_obj):
    mode = _call_maybe(network_obj, "fastestSupportedPHYMode")
    if mode is None:
        return ""
    try:
        if int(mode) >= 4:
            return "Y"
    except Exception:
        return ""
    return "N"


def _first_item(items):
    if items is None:
        return None
    try:
        iterator = iter(items)
        return next(iterator)
    except Exception:
        return None


def _mac_version_tuple():
    raw_version = platform.mac_ver()[0]
    if not raw_version:
        return ()
    pieces = raw_version.split(".")
    values = []
    for piece in pieces:
        try:
            values.append(int(piece))
        except Exception:
            break
    return tuple(values)


def _version_at_least(found, minimum):
    if not found:
        return False
    found_items = list(found)
    minimum_items = list(minimum)
    while len(found_items) < len(minimum_items):
        found_items.append(0)
    while len(minimum_items) < len(found_items):
        minimum_items.append(0)
    return tuple(found_items) >= tuple(minimum_items)


def _empty_text(value):
    if value is None:
        return True
    try:
        return str(value).strip() == ""
    except Exception:
        return False


# From these macOS versions CoreWLAN withholds BSSIDs / SSIDs unless the
# process holds Location Services authorization.
BSSID_REDACTION_VERSION = (13, 0)
SSID_REDACTION_VERSION = (14, 0)


def location_gated(mac_version=None):
    """True when this macOS withholds scan identifiers without Location access."""
    if mac_version is None:
        mac_version = _mac_version_tuple()
    return _version_at_least(mac_version, BSSID_REDACTION_VERSION)


def interpreter_bundle_id():
    """Return the running Python's app bundle identifier.

    Framework builds (python.org installers, Homebrew, Apple's Command Line
    Tools) run as Python.app and have one; Location Services can authorize
    only such processes. Returns "" when the interpreter is not an app (for
    example uv-managed python-build-standalone) and None when unknown.
    """
    try:
        from Foundation import NSBundle
    except ImportError:
        return None
    try:
        bundle_id = NSBundle.mainBundle().bundleIdentifier()
    except Exception:
        return None
    if not bundle_id:
        return ""
    return str(bundle_id)


def _should_attempt_location_prompt(records, mac_version=None):
    if not records:
        return False

    if mac_version is None:
        mac_version = _mac_version_tuple()

    total = len(records)
    missing_ssid = 0
    missing_bssid = 0

    for record in records:
        if _empty_text(record.ssid):
            missing_ssid += 1
        if _empty_text(record.bssid):
            missing_bssid += 1

    # On newer systems, fully empty SSID/BSSID scans are commonly caused by
    # missing location permission and can often be recovered after prompting.
    if missing_ssid == total and _version_at_least(
        mac_version, SSID_REDACTION_VERSION
    ):
        return True

    if missing_bssid == total and _version_at_least(
        mac_version, BSSID_REDACTION_VERSION
    ):
        return True

    return False


def _authorization_status(location_manager, core_location):
    # Prefer the instance property (macOS 11+); the class method is deprecated.
    try:
        return location_manager.authorizationStatus()
    except Exception:
        pass

    try:
        return getattr(core_location, "CLLocationManager").authorizationStatus()
    except Exception:
        return None


class _Namespace(object):
    def __init__(self, values):
        self.__dict__.update(values)


def load_corelocation():
    """Return an object exposing CLLocationManager, or None.

    Prefers the pyobjc-framework-CoreLocation bindings when installed and
    otherwise loads the system framework through pyobjc-core, so no extra
    dependency is needed just to request authorization.
    """
    try:
        import CoreLocation

        return CoreLocation
    except ImportError:
        pass
    try:
        import objc
    except ImportError:
        return None
    module_globals = {}
    try:
        objc.loadBundle(
            "CoreLocation",
            bundle_path="/System/Library/Frameworks/CoreLocation.framework",
            module_globals=module_globals,
        )
    except Exception:
        return None
    if "CLLocationManager" not in module_globals:
        return None
    return _Namespace(module_globals)


def spin_run_loop(seconds):
    """Run the current NSRunLoop so CoreLocation can deliver callbacks.

    CLLocationManager reports its real authorization status (and shows a
    prompt) only after the run loop has processed locationd's reply; a plain
    time.sleep() never lets that happen.
    """
    try:
        from Foundation import NSDate, NSRunLoop
    except ImportError:
        time.sleep(seconds)
        return
    NSRunLoop.currentRunLoop().runUntilDate_(
        NSDate.dateWithTimeIntervalSinceNow_(seconds)
    )


def _trigger_location_services_prompt(timeout_seconds=8):
    core_location = load_corelocation()
    if core_location is None:
        return False, "CoreLocation framework is unavailable"
    CoreLocation = core_location

    try:
        manager = CoreLocation.CLLocationManager.alloc().init()
    except Exception as error:
        return False, "CoreLocation init failed: %s" % error

    try:
        enabled = manager.locationServicesEnabled()
        if enabled is False:
            return False, "Location Services are disabled at the system level"
    except Exception:
        pass

    try:
        if hasattr(manager, "requestWhenInUseAuthorization"):
            manager.requestWhenInUseAuthorization()
        elif hasattr(manager, "requestAlwaysAuthorization"):
            manager.requestAlwaysAuthorization()
    except Exception:
        pass

    try:
        manager.startUpdatingLocation()
    except Exception:
        pass

    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        status = _authorization_status(manager, CoreLocation)
        if status in (3, 4):
            try:
                manager.stopUpdatingLocation()
            except Exception:
                pass
            return True, "Location permission granted"
        spin_run_loop(0.5)

    try:
        manager.stopUpdatingLocation()
    except Exception:
        pass
    return True, "Location permission request attempted"


def records_from_networks(networks):
    """Normalize CWNetwork-like objects into NetworkRecord instances.

    Shared by live CoreWLAN scans and replayed captures so both exercise the
    same interpretation path.
    """
    records = []
    if not networks:
        return records

    for network in networks:
        ssid = _call_maybe(network, "ssid")
        bssid = _call_maybe(network, "bssid")
        rssi = _call_maybe(network, "rssiValue")
        wlan_channel = _call_maybe(network, "wlanChannel")
        channel_num = _call_maybe(wlan_channel, "channelNumber")
        ht = _ht_flag(network)
        country = _country_code(network)
        security_text = _network_security_text(network)
        security_type = _call_maybe(network, "securityType")
        security_mode = _call_maybe(network, "securityMode")
        phy_mode = _call_maybe(network, "phyMode")
        scan_record = scan_record_subset(network)
        rsn, wpa = security_elements(scan_record)
        capabilities = None
        if scan_record is not None:
            capabilities = _int_or_none(scan_record.get("CAPABILITIES"))
        (
            security_label_text,
            label_confidence,
            label_evidence_id,
        ) = security_label(rsn, wpa, capabilities, security_text)

        channel_width = _call_maybe(wlan_channel, "channelWidth")
        width_mhz = CHANNEL_WIDTH_MHZ.get(_int_or_none(channel_width))
        description = None
        try:
            description = to_text(str(network))
        except Exception:
            pass
        extension = channel_extension(description)
        (
            channel_text,
            channel_confidence,
            channel_evidence_id,
        ) = channel_label(_int_or_none(channel_num), width_mhz, extension)

        raw = {
            "security_text": security_text,
            "security_int": _call_maybe(network, "security"),
            "security_type": security_type,
            "security_mode": security_mode,
            "phy_mode": phy_mode,
            "noise": _call_maybe(network, "noiseMeasurement"),
            "fastest_phy_mode": _call_maybe(network, "fastestSupportedPHYMode"),
            "ibss": _call_maybe(network, "ibss"),
            "channel_number": channel_num,
            "channel_width": channel_width,
            "channel_extension": extension,
            "channel_label_confidence": channel_confidence,
            "channel_label_evidence_id": channel_evidence_id,
            "scan_record": scan_record,
            "rsn": rsn,
            "wpa": wpa,
            "channel_band": _call_maybe(wlan_channel, "channelBand"),
            "security_type_bits": bit_observation(
                security_type, width=16, known_mask=rules_mask(SECURITY_TYPE_RULES)
            ),
            "security_type_decoded": _decode_security_type(security_type),
            "security_mode_bits": bit_observation(security_mode, width=16),
            "phy_mode_bits": bit_observation(phy_mode, width=16),
            "security_airport_label": security_label_text,
            "security_label_confidence": label_confidence,
            "security_label_evidence_id": label_evidence_id,
        }

        records.append(
            NetworkRecord(
                ssid=ssid,
                bssid=bssid,
                rssi=rssi,
                channel=channel_text or None,
                ht=ht,
                country_code=country,
                security=[security_label_text] if security_label_text else [],
                raw=raw,
            )
        )
    return records


class CoreWLANBackend(object):
    def __init__(self, interface_name=None):
        self.interface_name = interface_name
        self.framework = import_corewlan()
        self.resolved_interface_name = None
        self.location_prompt_note = None

    def scan_networks(self):
        """Return the raw CWNetwork objects from one scan.

        Retries once after a Location Services prompt when results look
        permission-blocked.
        """
        cw_interface = self._resolve_interface()
        networks = _scan_networks(cw_interface)

        if _should_attempt_location_prompt(records_from_networks(networks)):
            from airport_repl.identity import location_identity

            if location_identity()["problems"]:
                # macOS cannot tie this binary to an app it can read, so a
                # grant could never reach airportd. Skip the prompt and wait;
                # the CLI warning explains why.
                return list(networks or [])
            prompted, reason = _trigger_location_services_prompt()
            if prompted:
                networks = _scan_networks(cw_interface)
                self.location_prompt_note = reason

        return list(networks or [])

    def scan(self):
        """Return a list of NetworkRecord instances that keep raw values."""
        records = records_from_networks(self.scan_networks())
        if self.location_prompt_note is not None:
            for record in records:
                record.raw["location_prompt_attempted"] = 1
                record.raw["location_prompt_note"] = self.location_prompt_note
        return records

    def _resolve_interface(self):
        if isinstance(self.framework, dict):
            cw_interface = self.framework["CWInterface"]
        else:
            cw_interface = self.framework.CWInterface

        if self.interface_name:
            interface_obj = cw_interface.interfaceWithName_(self.interface_name)
            if interface_obj is None:
                raise CoreWLANUnavailable(
                    "Requested interface was not found: %s" % self.interface_name
                )
            self.resolved_interface_name = self.interface_name
            return interface_obj

        interface_names = cw_interface.interfaceNames()
        if not interface_names:
            raise CoreWLANUnavailable("No Wi-Fi interfaces were discovered")
        first_name = _first_item(interface_names)
        if first_name is None:
            raise CoreWLANUnavailable("No Wi-Fi interfaces were discovered")
        self.resolved_interface_name = first_name
        return cw_interface.interfaceWithName_(first_name)
