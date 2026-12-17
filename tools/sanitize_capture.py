#!/usr/bin/env python
"""Sanitize a raw CoreWLAN capture so it can be committed as a fixture.

Usage:
    python tools/sanitize_capture.py captures/private/scan.json \
        tests/fixtures/captures/scan_sanitized.json

Replaces SSIDs and BSSIDs (including inside the CWNetwork description) with
deterministic pseudonyms. Review the output before committing it.
"""

from __future__ import absolute_import

import os
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
)

from airport_repl.capture import (  # noqa: E402
    dump_capture,
    load_capture_file,
    sanitize_capture,
)


def main(argv):
    if len(argv) != 3:
        sys.stderr.write("usage: %s INPUT OUTPUT\n" % argv[0])
        return 2
    sanitized = sanitize_capture(load_capture_file(argv[1]))
    handle = open(argv[2], "w")
    try:
        dump_capture(sanitized, handle)
    finally:
        handle.close()
    sys.stderr.write(
        "wrote %s (%d networks); review before committing\n"
        % (argv[2], len(sanitized["networks"]))
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
