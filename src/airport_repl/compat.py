"""Small compatibility helpers for Python 2.6 through current Python."""

from __future__ import absolute_import

import subprocess
import sys


PY2 = sys.version_info[0] == 2

try:
    text_type = unicode
except NameError:
    text_type = str

try:
    binary_type = bytes
except NameError:
    binary_type = str


def to_text(value, encoding="utf-8", errors="replace"):
    """Return a text value without relying on modern-only APIs."""
    if isinstance(value, text_type):
        return value
    if isinstance(value, binary_type):
        return value.decode(encoding, errors)
    return text_type(value)


def check_output(command, env=None):
    """Python-2.6-compatible replacement for subprocess.check_output."""
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )
    stdout_data, stderr_data = process.communicate()
    if process.returncode != 0:
        error = RuntimeError(
            "command failed with status %s: %s"
            % (process.returncode, to_text(stderr_data))
        )
        error.returncode = process.returncode
        error.stdout = stdout_data
        error.stderr = stderr_data
        raise error
    return stdout_data
