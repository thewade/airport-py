"""Data-driven bit-field decoding with unknown-bit preservation."""

from __future__ import absolute_import


CONFIRMED = "confirmed"
STRONG = "strong"
TENTATIVE = "tentative"
UNKNOWN = "unknown"


class DecodeResult(object):
    def __init__(self, value, labels, matched_rules, known_mask, unknown_bits):
        self.value = value
        self.labels = labels
        self.matched_rules = matched_rules
        self.known_mask = known_mask
        self.unknown_bits = unknown_bits

    def as_dict(self):
        return {
            "value": self.value,
            "labels": list(self.labels),
            "matched_rules": list(self.matched_rules),
            "known_mask": self.known_mask,
            "unknown_bits": self.unknown_bits,
        }


def decode_bitfield(value, rules, width=32, minimum_confidence=None):
    """Decode an integer using ordered mask rules.

    Rule shape:
        (mask, expected, label, priority, confidence, evidence_id)
    """
    indexed = []
    index = 0
    for rule in rules:
        indexed.append((rule[3], index, rule))
        index += 1
    indexed.sort()

    labels = []
    matched_rules = []
    known_mask = 0

    for unused_priority, unused_index, rule in indexed:
        mask, expected, label, priority, confidence, evidence_id = rule
        if minimum_confidence is not None and confidence != minimum_confidence:
            continue
        if (value & mask) == expected:
            labels.append(label)
            matched_rules.append(
                {
                    "mask": mask,
                    "expected": expected,
                    "label": label,
                    "priority": priority,
                    "confidence": confidence,
                    "evidence_id": evidence_id,
                }
            )
            known_mask |= mask

    field_mask = (1 << width) - 1
    unknown_bits = value & field_mask & (~known_mask)
    return DecodeResult(value, labels, matched_rules, known_mask, unknown_bits)


# Populate only from recorded observations. Do not guess values.
#
# CWNetwork securityType (private selector) bits against CoreWLAN's own
# description category, macOS 27.2.1 (OBS-0003). Diagnostic only: the
# SECURITY column is built from the RSN/WPA elements, not from these bits.
# Shape: (mask, expected, label, priority, confidence, evidence_id).
SECURITY_TYPE_RULES = [
    (0x0002, 0x0002, "open", 10, TENTATIVE, "OBS-0003"),
    (0x0040, 0x0040, "wpa-personal", 20, TENTATIVE, "OBS-0003"),
    (0x0080, 0x0080, "wpa2-personal", 30, TENTATIVE, "OBS-0003"),
    (0x0400, 0x0400, "wpa-enterprise", 40, TENTATIVE, "OBS-0003"),
    (0x0800, 0x0800, "wpa2-enterprise", 50, TENTATIVE, "OBS-0003"),
    (0x1000, 0x1000, "wpa3-personal", 60, TENTATIVE, "OBS-0003"),
]


def rules_mask(rules):
    mask = 0
    for rule in rules:
        mask |= rule[0]
    return mask


def bit_observation(value, width=32, known_mask=0):
    """Return explicit bit-level details for reverse-engineering evidence."""
    if value is None:
        return {
            "value": None,
            "hex": None,
            "binary": None,
            "bits_set": [],
            "known_mask": known_mask,
            "known_mask_hex": _hex_width(known_mask, width),
            "residual_bits": None,
            "residual_hex": None,
            "residual_bits_set": [],
        }

    try:
        number = int(value)
    except Exception:
        return {
            "value": value,
            "hex": None,
            "binary": None,
            "bits_set": [],
            "known_mask": known_mask,
            "known_mask_hex": _hex_width(known_mask, width),
            "residual_bits": None,
            "residual_hex": None,
            "residual_bits_set": [],
        }

    field_mask = (1 << width) - 1
    masked_value = number & field_mask
    residual = masked_value & (field_mask & (~known_mask))

    return {
        "value": number,
        "hex": _hex_width(masked_value, width),
        "binary": _binary_width(masked_value, width),
        "bits_set": _bits_set(masked_value, width),
        "known_mask": known_mask,
        "known_mask_hex": _hex_width(known_mask, width),
        "residual_bits": residual,
        "residual_hex": _hex_width(residual, width),
        "residual_bits_set": _bits_set(residual, width),
    }


def _bits_set(value, width):
    bits = []
    index = 0
    while index < width:
        if (value & (1 << index)) != 0:
            bits.append(index)
        index += 1
    return bits


def _binary_width(value, width):
    text = bin(value)[2:]
    if len(text) < width:
        text = ("0" * (width - len(text))) + text
    return text


def _hex_width(value, width):
    digits = width // 4
    if (width % 4) != 0:
        digits += 1
    return "0x" + format(value, "0%dx" % digits)
