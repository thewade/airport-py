"""Deterministic rendering of normalized network records."""

from __future__ import absolute_import

from airport_repl.compat import to_text


DEFAULT_COLUMNS = (
    ("ssid", 32, "SSID"),
    ("bssid", 17, "BSSID"),
    ("rssi", 4, "RSSI"),
    ("channel", 7, "CHANNEL"),
    ("ht", 2, "HT"),
    ("country_code", 2, "CC"),
    ("security", 0, "SECURITY"),
)


def _field_text(record, field_name):
    value = getattr(record, field_name)
    if value is None:
        return ""
    if field_name == "security":
        return " ".join([to_text(item) for item in value])
    return to_text(value)


def _fit(value, width, align_right=False):
    if width <= 0:
        return value
    if len(value) > width:
        value = value[:width]
    if align_right:
        return value.rjust(width)
    return value.ljust(width)


def format_records(records, columns=None, include_header=True):
    """Render records. Replace profile details as reference behavior is learned."""
    if columns is None:
        columns = DEFAULT_COLUMNS

    lines = []
    if include_header:
        header_parts = []
        for field_name, width, heading in columns:
            align_right = field_name in ("rssi",)
            header_parts.append(_fit(heading, width, align_right))
        lines.append(" ".join(header_parts).rstrip())

    for record in records:
        parts = []
        for field_name, width, unused_heading in columns:
            align_right = field_name in ("rssi",)
            parts.append(_fit(_field_text(record, field_name), width, align_right))
        lines.append(" ".join(parts).rstrip())

    return "\n".join(lines) + "\n"


def format_security_debug(records):
    lines = []
    lines.append("SECURITY DEBUG")
    lines.append(
        "SSID                             BSSID             "
        "SECMODE TYPE  PHY  TYPE_HEX TYPE_BITS AIRPORT_LABEL"
    )

    for record in records:
        raw = record.raw or {}
        sec_mode = raw.get("security_mode")
        sec_type = raw.get("security_type")
        phy_mode = raw.get("phy_mode")
        sec_type_bits = raw.get("security_type_bits") or {}
        bits = sec_type_bits.get("bits_set") or []
        bits_text = ",".join([str(item) for item in bits])
        airport_label = raw.get("security_airport_label") or ""

        line = "%-32s %-17s %7s %5s %4s %-8s %-10s %s" % (
            _field_text(record, "ssid"),
            _field_text(record, "bssid"),
            "" if sec_mode is None else str(sec_mode),
            "" if sec_type is None else str(sec_type),
            "" if phy_mode is None else str(phy_mode),
            sec_type_bits.get("hex") or "",
            bits_text,
            airport_label,
        )
        lines.append(line.rstrip())

    return "\n".join(lines) + "\n"
