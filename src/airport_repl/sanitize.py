"""Deterministic pseudonyms for SSIDs and BSSIDs.

One Pseudonymizer is shared by everything sanitized together (a CoreWLAN
capture and the Apple ``airport -s`` text from the same evidence bundle), so
the same network gets the same pseudonym in every file and the files can
still be matched against each other.
"""

from __future__ import absolute_import

import re

from airport_repl.compat import to_text


# Apple's airport has printed BSSID octets without their leading zero
# ("0:1a:2b:3:..."), so accept one or two hex digits per octet.
LOOSE_BSSID_RE = re.compile(
    r"(?<![0-9A-Fa-f:])((?:[0-9A-Fa-f]{1,2}:){5}[0-9A-Fa-f]{1,2})(?![0-9A-Fa-f:])"
)

_LINE_WITH_BSSID = re.compile(
    r"^(\s*)(.*?)\s+((?:[0-9A-Fa-f]{1,2}:){5}[0-9A-Fa-f]{1,2})\s+-?\d+\s"
)
_LINE_WITHOUT_BSSID = re.compile(
    r"^(\s*)(.*?)\s+-?\d+\s+\S+\s+\S+\s+\S+\s+.+$"
)


def _canonical_bssid(text):
    return u":".join(octet.zfill(2) for octet in to_text(text).lower().split(":"))


def _match_bssid_style(original, pseudonym):
    """Write the pseudonym the way the original was written.

    Keeps dropped leading zeros and letter case, which are output-format
    evidence in their own right.
    """
    pieces = []
    original_octets = original.split(":")
    for index, octet in enumerate(pseudonym.split(":")):
        source = original_octets[index]
        if len(source) == 1:
            octet = octet.lstrip("0") or "0"
        if source.upper() == source and source.lower() != source:
            octet = octet.upper()
        pieces.append(octet)
    return u":".join(pieces)


class Pseudonymizer(object):
    """Assign pseudonyms in order of first appearance."""

    def __init__(self):
        self.ssids = {}
        self.bssids = {}

    def ssid(self, value):
        if not value:
            return value
        if value not in self.ssids:
            self.ssids[value] = u"NET_%04d" % (len(self.ssids) + 1)
        return self.ssids[value]

    def bssid(self, value):
        """Pseudonym for a BSSID, in the same octet style as the input."""
        if not value:
            return value
        key = _canonical_bssid(value)
        if key not in self.bssids:
            index = len(self.bssids) + 1
            # 02:... is a locally administered unicast prefix, never a real
            # vendor OUI.
            self.bssids[key] = u"02:00:00:00:%02x:%02x" % (
                (index >> 8) & 0xFF,
                index & 0xFF,
            )
        return _match_bssid_style(to_text(value), self.bssids[key])

    def scrub_bssids(self, text):
        """Replace every BSSID-shaped token in free text."""
        return LOOSE_BSSID_RE.sub(lambda match: self.bssid(match.group(1)), text)


def _is_header(line):
    return "SSID" in line and "BSSID" in line and "SECURITY" in line


def sanitize_airport_text(text, pseudonymizer):
    """Sanitize Apple ``airport -s`` output, keeping its column layout.

    The SSID column is right-aligned, so a pseudonym is padded to the width
    the original SSID occupied. Any BSSID-shaped token anywhere in the text
    is replaced as well, so lines the table pattern does not recognise
    cannot leak one.
    """
    text = to_text(text)
    lines = text.split(u"\n")
    seen_header = False
    result = []
    for line in lines:
        if not seen_header:
            if _is_header(line):
                seen_header = True
            result.append(pseudonymizer.scrub_bssids(line))
            continue
        result.append(_sanitize_table_line(line, pseudonymizer))
    return u"\n".join(result)


def _sanitize_table_line(line, pseudonymizer):
    stripped = line.strip()
    if stripped == u"" or stripped.startswith(u"WARNING") or stripped.startswith(
        u"ERROR"
    ):
        return pseudonymizer.scrub_bssids(line)
    match = _LINE_WITH_BSSID.match(line) or _LINE_WITHOUT_BSSID.match(line)
    if match is None:
        return pseudonymizer.scrub_bssids(line)
    ssid = match.group(2)
    if ssid:
        width = match.end(2)
        line = pseudonymizer.ssid(ssid).rjust(width) + line[width:]
    return pseudonymizer.scrub_bssids(line)
