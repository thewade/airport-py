"""Read-only probing helpers for explicit Objective-C properties/KVC keys."""

from __future__ import absolute_import

from airport_repl.match import match_records
from airport_repl.parse import parse_airport_scan, parse_configure_mac_scan
from airport_repl.report import mapping_rows, render_mapping_table


SAFE_ATTRIBUTE_NAMES = (
    "ssid",
    "bssid",
    "rssiValue",
    "wlanChannel",
    "countryCode",
    "securityMode",
    "ibss",
)


def safe_probe(network, extra_kvc_keys=None):
    result = {"attributes": {}, "kvc": {}, "errors": {}}

    for name in SAFE_ATTRIBUTE_NAMES:
        try:
            value = getattr(network, name)
            if callable(value):
                value = value()
            result["attributes"][name] = value
        except Exception as error:
            result["errors"]["attribute:%s" % name] = repr(error)

    for key in extra_kvc_keys or []:
        try:
            result["kvc"][key] = network.valueForKey_(key)
        except Exception as error:
            result["errors"]["kvc:%s" % key] = repr(error)

    return result


def build_initial_mapping_report(airport_output_text, corewlan_output_text):
    """Build a first-pass table that aligns airport and CoreWLAN fields."""
    airport_records = parse_airport_scan(airport_output_text)
    corewlan_parsed = parse_configure_mac_scan(corewlan_output_text)
    corewlan_records = corewlan_parsed["records"]

    matched = match_records(airport_records, corewlan_records)
    rows = mapping_rows(matched)

    return {
        "airport_records": airport_records,
        "corewlan_records": corewlan_records,
        "corewlan_warnings": corewlan_parsed["warnings"],
        "matches": matched,
        "rows": rows,
        "table": render_mapping_table(rows),
    }
