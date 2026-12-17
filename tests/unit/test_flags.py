from __future__ import absolute_import

import unittest

from airport_repl.flags import CONFIRMED, TENTATIVE, bit_observation, decode_bitfield


class DecodeBitfieldTests(unittest.TestCase):
    def test_preserves_unknown_bits_and_order(self):
        rules = [
            (0x04, 0x04, "second", 20, TENTATIVE, "OBS-002"),
            (0x03, 0x01, "first", 10, CONFIRMED, "OBS-001"),
        ]
        result = decode_bitfield(0x0D, rules, width=8)
        self.assertEqual(result.labels, ["first", "second"])
        self.assertEqual(result.known_mask, 0x07)
        self.assertEqual(result.unknown_bits, 0x08)

    def test_multi_bit_enum_rule_is_exact(self):
        rules = [
            (0x03, 0x01, "mode-one", 10, CONFIRMED, "OBS-001"),
            (0x03, 0x02, "mode-two", 20, CONFIRMED, "OBS-002"),
        ]
        self.assertEqual(decode_bitfield(0x01, rules, width=8).labels, ["mode-one"])
        self.assertEqual(decode_bitfield(0x02, rules, width=8).labels, ["mode-two"])


class BitObservationTests(unittest.TestCase):
    def test_reports_hex_binary_and_residual_bits(self):
        observed = bit_observation(0x0D, width=8, known_mask=0x07)
        self.assertEqual(observed["hex"], "0x0d")
        self.assertEqual(observed["binary"], "00001101")
        self.assertEqual(observed["bits_set"], [0, 2, 3])
        self.assertEqual(observed["residual_bits"], 0x08)
        self.assertEqual(observed["residual_bits_set"], [3])

    def test_none_value_is_preserved(self):
        observed = bit_observation(None, width=16)
        self.assertEqual(observed["value"], None)
        self.assertEqual(observed["bits_set"], [])
