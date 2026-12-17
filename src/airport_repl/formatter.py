"""Deterministic rendering of normalized network records."""

from __future__ import absolute_import

from airport_repl.compat import to_text


LEFT = "left"
RIGHT = "right"

# Column layout of Apple's `airport -s` table, taken from the macOS 10.15.8
# capture in tests/golden/remote_2026-07-28_10.15.8.expected.txt:
#   - SSID is right-aligned in 32 columns;
#   - every other fixed column is left-aligned;
#   - columns are separated by a single space;
#   - SECURITY is the unbounded final column.
# Shape: (field_name, width, heading, alignment). Width 0 means unbounded.
DEFAULT_COLUMNS = (
    ("ssid", 32, "SSID", RIGHT),
    ("bssid", 17, "BSSID", LEFT),
    ("rssi", 4, "RSSI", LEFT),
    ("channel", 7, "CHANNEL", LEFT),
    ("ht", 2, "HT", LEFT),
    ("country_code", 2, "CC", LEFT),
    ("security", 0, "SECURITY (auth/unicast/group)", LEFT),
)


def _field_text(record, field_name):
    value = getattr(record, field_name)
    if value is None:
        return u""
    if field_name == "security":
        return u" ".join([to_text(item) for item in value])
    return to_text(value)


def _fit(value, width, alignment):
    # Truncation of over-wide values is not yet verified against the Apple
    # command; it keeps columns aligned until a long-SSID capture exists.
    if width <= 0:
        return value
    if len(value) > width:
        value = value[:width]
    if alignment == RIGHT:
        return value.rjust(width)
    return value.ljust(width)


def _render_row(cells, columns):
    parts = []
    index = 0
    for column in columns:
        parts.append(_fit(cells[index], column[1], column[3]))
        index += 1
    return u" ".join(parts).rstrip()


def format_records(records, columns=None, include_header=True):
    """Render records as an airport-style scan table ending in a newline."""
    if columns is None:
        columns = DEFAULT_COLUMNS

    lines = []
    if include_header:
        lines.append(_render_row([to_text(column[2]) for column in columns], columns))

    for record in records:
        cells = [_field_text(record, column[0]) for column in columns]
        lines.append(_render_row(cells, columns))

    return u"\n".join(lines) + u"\n"


def format_security_debug(records):
    lines = []
    lines.append(u"SECURITY DEBUG")
    lines.append(
        u"SSID                             BSSID             "
        u"SECMODE TYPE  PHY  TYPE_HEX TYPE_BITS AIRPORT_LABEL"
    )

    for record in records:
        raw = record.raw or {}
        sec_mode = raw.get("security_mode")
        sec_type = raw.get("security_type")
        phy_mode = raw.get("phy_mode")
        sec_type_bits = raw.get("security_type_bits") or {}
        bits = sec_type_bits.get("bits_set") or []
        bits_text = u",".join([to_text(item) for item in bits])
        airport_label = raw.get("security_airport_label") or u""

        line = u"%-32s %-17s %7s %5s %4s %-8s %-10s %s" % (
            _field_text(record, "ssid"),
            _field_text(record, "bssid"),
            u"" if sec_mode is None else to_text(sec_mode),
            u"" if sec_type is None else to_text(sec_type),
            u"" if phy_mode is None else to_text(phy_mode),
            to_text(sec_type_bits.get("hex") or u""),
            bits_text,
            to_text(airport_label),
        )
        lines.append(line.rstrip())

    return u"\n".join(lines) + u"\n"
