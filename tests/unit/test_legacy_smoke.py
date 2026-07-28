from __future__ import absolute_import

import unittest

from airport_repl.flags import CONFIRMED, decode_bitfield
from airport_repl.model import NetworkRecord


class LegacySmokeTests(unittest.TestCase):
    def test_model_preserves_raw_value(self):
        record = NetworkRecord(raw={"flags": 7})
        self.assertEqual(record.as_dict()["raw"]["flags"], 7)

    def test_decoder(self):
        rules = [(0x01, 0x01, "set", 10, CONFIRMED, "OBS-001")]
        result = decode_bitfield(0x03, rules, width=8)
        self.assertEqual(result.labels, ["set"])
        self.assertEqual(result.unknown_bits, 0x02)
