from __future__ import absolute_import

from airport_repl.model import NetworkRecord


def test_raw_values_are_preserved():
    record = NetworkRecord(ssid="x", raw={"security_flags": 4660})
    assert record.as_dict()["raw"]["security_flags"] == 4660
