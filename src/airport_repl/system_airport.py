"""Discovery and invocation of the Apple reference executable."""

from __future__ import absolute_import

import os

from airport_repl.compat import check_output


CANDIDATE_PATHS = (
    "/System/Library/PrivateFrameworks/Apple80211.framework/Versions/Current/Resources/airport",
    "/usr/sbin/airport",
    # Common user-made symlink; the reference host for the 10.15.8 golden
    # used it.
    "/usr/local/bin/airport",
)


def find_airport_executable(extra_path=None):
    candidates = []
    if extra_path:
        candidates.append(extra_path)
    candidates.extend(CANDIDATE_PATHS)
    for path in candidates:
        if path and os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


def scan_reference(extra_path=None):
    executable = find_airport_executable(extra_path)
    if executable is None:
        raise RuntimeError("Apple airport reference executable was not found")
    return check_output([executable, "-s"])
