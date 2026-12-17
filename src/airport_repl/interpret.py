"""Apple-style labels built from raw scan values.

Pure Python: no CoreWLAN calls. corewlan.py gathers the raw values and calls
these functions, so live scans, replayed captures and unit tests share one
interpretation path.

Every table entry carries a confidence and an evidence identifier from
docs/observations/. Values without an entry are rendered visibly (as their
decimal suite number) rather than dropped or guessed.
"""

from __future__ import absolute_import

import re

from airport_repl.flags import CONFIRMED, STRONG, TENTATIVE, UNKNOWN


# IEEE 802.11 AKM suite selector (00-0F-AC:n) -> Apple `airport -s` spelling.
# Shape: suite -> (label, confidence, evidence_id).
AKM_LABELS = {
    1: ("802.1x", TENTATIVE, "OBS-0003"),
    2: ("PSK", STRONG, "OBS-0003"),
    8: ("SAE", STRONG, "OBS-0003"),
}

# IEEE 802.11 cipher suite selector (00-0F-AC:n) -> Apple spelling.
CIPHER_LABELS = {
    2: ("TKIP", TENTATIVE, "OBS-0003"),
    4: ("AES", STRONG, "OBS-0003"),
}

# 802.11 Capability Information field, Privacy bit (bit 4).
CAPABILITY_PRIVACY = 0x0010

_CONFIDENCE_ORDER = (CONFIRMED, STRONG, TENTATIVE, UNKNOWN)

# CoreWLAN description text -> Apple label, used only when the scan record
# with the RSN/WPA elements is unavailable (older captures, older macOS).
_DESCRIPTION_FALLBACK = {
    u"WPA2 Personal": (u"WPA2(PSK/AES/AES)", TENTATIVE, "OBS-0002"),
    u"WPA2/WPA3 Personal": (u"WPA2(PSK,SAE/AES/AES)", TENTATIVE, "OBS-0002"),
    u"Open": (u"NONE", TENTATIVE, "OBS-0003"),
}


def _weakest(confidences):
    worst = 0
    for confidence in confidences:
        if confidence in _CONFIDENCE_ORDER:
            index = _CONFIDENCE_ORDER.index(confidence)
        else:
            index = len(_CONFIDENCE_ORDER) - 1
        if index > worst:
            worst = index
    return _CONFIDENCE_ORDER[worst]


def _suite_text(suites, table, confidences):
    names = []
    for suite in suites:
        entry = table.get(suite)
        if entry is None:
            names.append(u"%d" % suite)
            confidences.append(UNKNOWN)
        else:
            names.append(entry[0])
            confidences.append(entry[1])
    return u",".join(names)


def _element_text(prefix, element, confidences):
    """Render one RSN or WPA element as PREFIX(auth/unicast/group)."""
    group = element.get("group")
    group_list = []
    if group is not None:
        group_list = [group]
    return u"%s(%s/%s/%s)" % (
        prefix,
        _suite_text(element.get("akm") or [], AKM_LABELS, confidences),
        _suite_text(element.get("unicast") or [], CIPHER_LABELS, confidences),
        _suite_text(group_list, CIPHER_LABELS, confidences),
    )


def security_label(rsn=None, wpa=None, capabilities=None, description_text=None):
    """Return (label, confidence, evidence_id) for the SECURITY column.

    rsn and wpa are dicts with keys akm (list), unicast (list) and group
    (int or None), as produced by corewlan.security_elements, or None when
    the element is absent. capabilities is the 802.11 capability field.
    description_text is CoreWLAN's coarse category, used as a fallback.
    """
    if rsn is not None or wpa is not None:
        confidences = []
        parts = []
        # WPA before WPA2: tentative, see OBS-0003.
        if wpa is not None:
            parts.append(_element_text(u"WPA", wpa, confidences))
            confidences.append(TENTATIVE)
        if rsn is not None:
            parts.append(_element_text(u"WPA2", rsn, confidences))
            if 2 not in (rsn.get("akm") or []):
                # RSN without PSK (SAE-only, 802.1x) is still labelled WPA2
                # by analogy with the transition case; unverified.
                confidences.append(TENTATIVE)
        return (u" ".join(parts), _weakest(confidences), "OBS-0003")

    if capabilities is not None:
        if capabilities & CAPABILITY_PRIVACY:
            return (u"WEP", TENTATIVE, "OBS-0003")
        return (u"NONE", TENTATIVE, "OBS-0003")

    text = description_text or u""
    if text in _DESCRIPTION_FALLBACK:
        return _DESCRIPTION_FALLBACK[text]
    if text:
        return (text, UNKNOWN, "OBS-UNMAPPED")
    return (u"", UNKNOWN, "OBS-UNMAPPED")


# CWChannelWidth (public CoreWLAN enum) -> MHz.
CHANNEL_WIDTH_MHZ = {
    0: None,
    1: 20,
    2: 40,
    3: 80,
    4: 160,
}

_EXTENSION_RE = re.compile(r"channelWidth=\{40MHz\(([+-]1)\)\}")


def channel_extension(description):
    """Return '+1' or '-1' from a CWNetwork/CWChannel description, or None."""
    if not description:
        return None
    match = _EXTENSION_RE.search(description)
    if match:
        return match.group(1)
    return None


def channel_label(number, width_mhz=None, extension=None):
    """Return (label, confidence, evidence_id) for the CHANNEL column.

    Apple prints a 40 MHz channel as N,+1 or N,-1 (secondary channel above
    or below) and other widths as the primary channel number (OBS-0004).
    """
    if number is None:
        return (u"", UNKNOWN, "OBS-0004")
    text = u"%d" % int(number)
    if width_mhz == 40:
        if extension in ("+1", "-1"):
            return (text + u"," + extension, STRONG, "OBS-0004")
        return (text, UNKNOWN, "OBS-0004")
    return (text, TENTATIVE, "OBS-0004")
