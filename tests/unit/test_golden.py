"""Golden-output tests: normalized records -> exact Apple airport text.

Golden files are reviewed artifacts. When a test here fails, fix the
formatter or explain the reference difference; never regenerate the
expected text from the formatter.
"""

from __future__ import absolute_import

import json
import os
import unittest

from _support import GOLDEN_DIR, read_text

from airport_repl.formatter import format_records
from airport_repl.model import NetworkRecord


def _golden_cases():
    names = []
    for filename in sorted(os.listdir(GOLDEN_DIR)):
        if filename.endswith(".records.json"):
            names.append(filename[: -len(".records.json")])
    return names


def _load_records(name):
    data = json.loads(read_text(os.path.join(GOLDEN_DIR, name + ".records.json")))
    records = []
    for item in data["records"]:
        records.append(
            NetworkRecord(
                ssid=item["ssid"],
                bssid=item["bssid"],
                rssi=item["rssi"],
                channel=item["channel"],
                ht=item["ht"],
                country_code=item["country_code"],
                security=item["security"],
            )
        )
    return records


class GoldenOutputTests(unittest.TestCase):
    def test_golden_cases_exist(self):
        self.assertTrue(_golden_cases())

    def test_formatter_matches_every_golden_file(self):
        for name in _golden_cases():
            expected = read_text(os.path.join(GOLDEN_DIR, name + ".expected.txt"))
            actual = format_records(_load_records(name))
            if actual != expected:
                expected_lines = expected.splitlines()
                actual_lines = actual.splitlines()
                for index in range(max(len(expected_lines), len(actual_lines))):
                    want = index < len(expected_lines) and expected_lines[index]
                    got = index < len(actual_lines) and actual_lines[index]
                    if want != got:
                        self.fail(
                            "%s line %d differs\nexpected: %r\nactual:   %r"
                            % (name, index + 1, want, got)
                        )
                self.fail("%s differs (line endings or final newline)" % name)
