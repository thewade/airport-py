"""Parsers for airport-style table output and sample CoreWLAN script output."""

from __future__ import absolute_import

import re


def _to_int(text):
    if text is None:
        return None
    value = text.strip()
    if value == "":
        return None
    try:
        return int(value)
    except Exception:
        return None


BSSID_RE = r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}"


LINE_WITH_BSSID = re.compile(
    r"^\s*(.*?)\s+(%s)\s+(-?\d+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(.+)$"
    % BSSID_RE
)


LINE_WITHOUT_BSSID = re.compile(
    r"^\s*(.*?)\s+(-?\d+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(.+)$"
)


def _parse_table_line(line):
    match = LINE_WITH_BSSID.match(line)
    if match:
        ssid, bssid, rssi_text, channel_text, ht, cc, security = match.groups()
    else:
        match = LINE_WITHOUT_BSSID.match(line)
        if not match:
            return None
        ssid, rssi_text, channel_text, ht, cc, security = match.groups()
        bssid = ""

    if cc == "":
        cc = "--"

    return {
        "ssid": ssid,
        "bssid": bssid,
        "rssi": _to_int(rssi_text),
        "channel": channel_text,
        "ht": ht,
        "country_code": cc,
        "security": security,
        "raw_line": line,
    }


def parse_airport_scan(text):
    """Parse output from airport -s into normalized dictionaries."""
    lines = text.splitlines()
    header = None
    records = []

    for line in lines:
        if "SSID" in line and "BSSID" in line and "SECURITY" in line:
            header = line
            break

    if header is None:
        return records

    start = lines.index(header) + 1
    for line in lines[start:]:
        if line.strip() == "":
            continue
        if line.lstrip().startswith("WARNING") or line.lstrip().startswith("ERROR"):
            continue
        parsed = _parse_table_line(line)
        if parsed is not None:
            records.append(parsed)
    return records


def parse_configure_mac_scan(text):
    """Parse output from configure_mac_device.py get_available_networks."""
    lines = text.splitlines()
    records = []
    warnings = []

    header = None
    for line in lines:
        if "SSID" in line and "BSSID" in line and "SECURITY" in line:
            header = line
            break

    if header is None:
        return {"records": records, "warnings": warnings}

    start = lines.index(header) + 1
    for line in lines[start:]:
        stripped = line.strip()
        if stripped == "":
            continue
        if stripped.startswith("WARNING") or stripped.startswith("ERROR"):
            warnings.append(stripped)
            continue
        if stripped.startswith("For additional info"):
            warnings.append(stripped)
            continue
        parsed = _parse_table_line(line)
        if parsed is not None:
            records.append(parsed)

    return {"records": records, "warnings": warnings}
