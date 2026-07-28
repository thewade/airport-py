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
