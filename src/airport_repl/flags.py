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
SECURITY_RULES = []
