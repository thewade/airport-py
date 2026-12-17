"""Shared helpers for unit tests that run under unittest (Python 2.7) and pytest.

Avoid pytest-only fixtures such as monkeypatch/capsys so that
tests/legacy_runner.py can execute every test on Python 2.
"""

from __future__ import absolute_import

import io
import os
import sys


TESTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_DIR = os.path.dirname(TESTS_DIR)
FIXTURES_DIR = os.path.join(TESTS_DIR, "fixtures")
GOLDEN_DIR = os.path.join(TESTS_DIR, "golden")


def fixture_path(*parts):
    return os.path.join(FIXTURES_DIR, *parts)


def read_text(path):
    handle = io.open(path, "r", encoding="utf-8", newline="")
    try:
        return handle.read()
    finally:
        handle.close()


def read_fixture(*parts):
    return read_text(fixture_path(*parts))


def read_scan_fixture(name):
    return read_fixture("scans", name)


class Patcher(object):
    """Minimal attribute patcher; call restore() in tearDown."""

    def __init__(self):
        self._saved = []

    def setattr(self, target, name, value):
        self._saved.append((target, name, getattr(target, name)))
        setattr(target, name, value)

    def restore(self):
        while self._saved:
            target, name, value = self._saved.pop()
            setattr(target, name, value)


class _BytesCapture(object):
    """Python 2 stand-in for a piped sys.stdout: accepts only bytes."""

    def __init__(self):
        self._buffer = io.BytesIO()

    def write(self, data):
        if not isinstance(data, bytes):
            data = data.encode("ascii")  # mimics Python 2's implicit encode
        self._buffer.write(data)

    def flush(self):
        pass

    def getvalue(self):
        return self._buffer.getvalue().decode("utf-8")


class CapturedOutput(object):
    """Replace sys.stdout/sys.stderr with in-memory streams.

    On Python 2 the replacements behave like byte-oriented pipes so tests
    catch unicode that would fail when the CLI output is redirected.
    """

    def __init__(self):
        self._saved = None
        self.stdout = None
        self.stderr = None

    def start(self):
        self._saved = (sys.stdout, sys.stderr)
        if sys.version_info[0] == 2:
            self.stdout = _BytesCapture()
            self.stderr = _BytesCapture()
        else:
            self.stdout = io.StringIO()
            self.stderr = io.StringIO()
        sys.stdout = self.stdout
        sys.stderr = self.stderr
        return self

    def stop(self):
        if self._saved is not None:
            sys.stdout, sys.stderr = self._saved
            self._saved = None

    def out(self):
        return self.stdout.getvalue()

    def err(self):
        return self.stderr.getvalue()
