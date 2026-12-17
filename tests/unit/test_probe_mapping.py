from __future__ import absolute_import

import unittest

from _support import read_scan_fixture

from airport_repl.probe import build_initial_mapping_report


class ProbeMappingTests(unittest.TestCase):
    def test_mapping_report_has_rows_and_table(self):
        report = build_initial_mapping_report(
            read_scan_fixture("airport_s_sample_sanitized.txt"),
            read_scan_fixture("configure_mac_sample_sanitized.txt"),
        )
        self.assertEqual(len(report["airport_records"]), 4)
        self.assertEqual(len(report["corewlan_records"]), 4)
        self.assertEqual(len(report["rows"]), 4)
        self.assertTrue("UNEXPLAINED" in report["table"])
        self.assertTrue(report["corewlan_warnings"])
