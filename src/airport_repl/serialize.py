"""Stable JSON serialization for captures and fixtures."""

from __future__ import absolute_import

import json


def dump_records(records, stream, metadata=None):
    payload = {
        "schema_version": 1,
        "metadata": metadata or {},
        "records": [record.as_dict() for record in records],
    }
    json.dump(payload, stream, indent=2, sort_keys=True)
    stream.write("\n")
