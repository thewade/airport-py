"""Field-mapping report builders for early reverse-engineering evidence."""

from __future__ import absolute_import


def _text(value):
    if value is None:
        return ""
    return str(value)


def mapping_rows(match_result):
    rows = []
    for matched in match_result.get("matches", []):
        left = matched.get("airport")
        right = matched.get("corewlan")
        rows.append(
            {
                "match_type": matched.get("match_type"),
                "ssid": _text(left.get("ssid")),
                "airport_bssid": _text(left.get("bssid")),
                "corewlan_bssid": _text(right.get("bssid")),
                "airport_rssi": _text(left.get("rssi")),
                "corewlan_rssi": _text(right.get("rssi")),
                "airport_channel": _text(left.get("channel")),
                "corewlan_channel": _text(right.get("channel")),
                "airport_ht": _text(left.get("ht")),
                "corewlan_ht": _text(right.get("ht")),
                "airport_cc": _text(left.get("country_code")),
                "corewlan_cc": _text(right.get("country_code")),
                "airport_security": _text(left.get("security")),
                "corewlan_security": _text(right.get("security")),
                "suspected_relationship": "direct string/number mapping",
                "unexplained": "security internals remain undocumented",
            }
        )
    return rows


def render_mapping_table(rows):
    columns = [
        ("SSID", "ssid", 20),
        ("A_RSSI", "airport_rssi", 7),
        ("C_RSSI", "corewlan_rssi", 7),
        ("A_CH", "airport_channel", 8),
        ("C_CH", "corewlan_channel", 8),
        ("A_SEC", "airport_security", 22),
        ("C_SEC", "corewlan_security", 22),
        ("MATCH", "match_type", 10),
        ("UNEXPLAINED", "unexplained", 34),
    ]

    def fit(value, width):
        value = _text(value)
        if len(value) > width:
            return value[:width]
        return value.ljust(width)

    header_parts = []
    for heading, unused_key, width in columns:
        header_parts.append(fit(heading, width))
    lines = [" ".join(header_parts).rstrip()]

    for row in rows:
        parts = []
        for unused_heading, key, width in columns:
            parts.append(fit(row.get(key, ""), width))
        lines.append(" ".join(parts).rstrip())

    return "\n".join(lines) + "\n"
