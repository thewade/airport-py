"""Matching helpers for airport and CoreWLAN scan records."""

from __future__ import absolute_import


def _record_key(record):
    return (record.get("ssid") or "", record.get("bssid") or "")


def _ssid_key(record):
    return record.get("ssid") or ""


def _rssi_distance(left, right):
    left_rssi = left.get("rssi")
    right_rssi = right.get("rssi")
    if left_rssi is None or right_rssi is None:
        return 9999
    return abs(left_rssi - right_rssi)


def match_records(airport_records, corewlan_records):
    """Match records by SSID+BSSID first, then SSID with nearest RSSI."""
    airport = list(airport_records)
    core = list(corewlan_records)

    used_airport = {}
    used_core = {}
    matches = []

    i = 0
    while i < len(airport):
        left = airport[i]
        left_key = _record_key(left)
        if left_key[0] != "" and left_key[1] != "":
            j = 0
            while j < len(core):
                right = core[j]
                if j in used_core:
                    j += 1
                    continue
                if _record_key(right) == left_key:
                    used_airport[i] = True
                    used_core[j] = True
                    matches.append(
                        {
                            "airport": left,
                            "corewlan": right,
                            "match_type": "ssid_bssid",
                        }
                    )
                    break
                j += 1
        i += 1

    i = 0
    while i < len(airport):
        if i in used_airport:
            i += 1
            continue
        left = airport[i]
        left_ssid = _ssid_key(left)
        if left_ssid == "":
            i += 1
            continue

        best_index = None
        best_distance = None
        j = 0
        while j < len(core):
            if j in used_core:
                j += 1
                continue
            right = core[j]
            if _ssid_key(right) != left_ssid:
                j += 1
                continue
            distance = _rssi_distance(left, right)
            if best_index is None or distance < best_distance:
                best_index = j
                best_distance = distance
            j += 1

        if best_index is not None:
            used_airport[i] = True
            used_core[best_index] = True
            matches.append(
                {
                    "airport": left,
                    "corewlan": core[best_index],
                    "match_type": "ssid_only",
                }
            )
        i += 1

    only_airport = []
    only_corewlan = []

    i = 0
    while i < len(airport):
        if i not in used_airport:
            only_airport.append(airport[i])
        i += 1

    i = 0
    while i < len(core):
        if i not in used_core:
            only_corewlan.append(core[i])
        i += 1

    return {
        "matches": matches,
        "only_airport": only_airport,
        "only_corewlan": only_corewlan,
    }
