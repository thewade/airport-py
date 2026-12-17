from __future__ import absolute_import

import json
import unittest

from _support import read_scan_fixture

from airport_repl.match import match_records
from airport_repl.parse import parse_airport_scan, parse_configure_mac_scan


class RemoteFixturePipelineTests(unittest.TestCase):
    def test_metadata_is_present(self):
        metadata = json.loads(read_scan_fixture("remote_2026-07-28_metadata.json"))
        self.assertEqual(metadata["host"], "wades-mbp")
        self.assertEqual(metadata["interface"], "en0")

    def test_parse_and_match_pipeline(self):
        airport_records = parse_airport_scan(
            read_scan_fixture("remote_2026-07-28_airport_sanitized.txt")
        )
        corewlan_records = parse_configure_mac_scan(
            read_scan_fixture("remote_2026-07-28_configure_mac_sanitized.txt")
        )["records"]

        matched = match_records(airport_records, corewlan_records)

        self.assertTrue(len(airport_records) >= 10)
        self.assertTrue(len(corewlan_records) >= 20)
        self.assertTrue(len(matched["matches"]) >= 10)
        self.assertTrue(matched["only_airport"])
