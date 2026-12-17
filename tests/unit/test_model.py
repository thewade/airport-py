from __future__ import absolute_import

import unittest

from airport_repl.model import NetworkRecord


class NetworkRecordTests(unittest.TestCase):
    def test_raw_values_are_preserved(self):
        record = NetworkRecord(ssid="x", raw={"security_flags": 4660})
        self.assertEqual(record.as_dict()["raw"]["security_flags"], 4660)
