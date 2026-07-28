#!/usr/bin/env python
"""Minimal Python-2.6-compatible test runner for pure unittest test modules."""

from __future__ import absolute_import

import os
import sys
import unittest


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
UNIT = os.path.join(ROOT, "tests", "unit")

if SRC not in sys.path:
    sys.path.insert(0, SRC)
if UNIT not in sys.path:
    sys.path.insert(0, UNIT)


def load_suite():
    suite = unittest.TestSuite()
    for filename in sorted(os.listdir(UNIT)):
        if not filename.startswith("test_") or not filename.endswith(".py"):
            continue
        module_name = filename[:-3]
        module = __import__(module_name)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    return suite


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(load_suite())
    raise SystemExit(0 if result.wasSuccessful() else 1)
