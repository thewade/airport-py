from __future__ import absolute_import

import unittest

from _support import Patcher

from airport_repl import cli, diagnostics
from airport_repl.model import NetworkRecord

ADHOC_OUTPUT = """Executable=/x/python3.12
Identifier=-
Format=Mach-O thin (arm64)
CodeDirectory v=20400 size=140104 flags=0x20002(adhoc,linker-signed) hashes=4375+0
Signature=adhoc
Info.plist=not bound
TeamIdentifier=not set
"""

APPLE_OUTPUT = """Executable=/x/Python
Identifier=com.apple.python3
CodeDirectory v=20400 size=629 flags=0x0(none) hashes=9+7 location=embedded
Signature size=4567
Authority=Software Signing
Authority=Apple Code Signing Certification Authority
Authority=Apple Root CA
TeamIdentifier=59GAB85EFG
"""


class _Net(object):
    def __init__(self, ssid, bssid):
        self._ssid = ssid
        self._bssid = bssid

    def ssid(self):
        return self._ssid

    def bssid(self):
        return self._bssid


class CodesignParsingTests(unittest.TestCase):
    def test_adhoc(self):
        summary = diagnostics.parse_codesign_output(ADHOC_OUTPUT)
        self.assertEqual(summary["Identifier"], "-")
        self.assertEqual(summary["flags"], "0x20002(adhoc,linker-signed)")
        self.assertEqual(diagnostics.signature_kind(summary), "ad-hoc")

    def test_apple_signed(self):
        summary = diagnostics.parse_codesign_output(APPLE_OUTPUT)
        self.assertEqual(summary["TeamIdentifier"], "59GAB85EFG")
        self.assertEqual(len(summary["authorities"]), 3)
        self.assertEqual(
            diagnostics.signature_kind(summary), "signed by Software Signing"
        )

    def test_empty(self):
        summary = diagnostics.parse_codesign_output("")
        self.assertEqual(diagnostics.signature_kind(summary), "unsigned or unknown")


def _ident(problems=(), bundle_id="org.python.python", blocked_at=None):
    return {
        "binary": "/x/Python.app/Contents/MacOS/Python",
        "app": "/x/Python.app",
        "bundle_id": bundle_id,
        "signing_id": bundle_id or "-",
        "plist_bound": bool(bundle_id),
        "blocked_at": blocked_at,
        "problems": list(problems),
    }


NOT_AN_APP = _ident(["not-an-app", "unreadable-by-locationd"], bundle_id=None,
                    blocked_at="/Users/me")
UNSIGNED = dict(_ident(["not-signed-as-app"], "dev.example.py"), signing_id="-")
IN_HOME = _ident(["unreadable-by-locationd"], "dev.example.py",
                 blocked_at="/Users/me")


class DiagnosticsRunTests(unittest.TestCase):
    def setUp(self):
        self.patcher = Patcher()
        self.patcher.setattr(
            diagnostics, "codesign_summary", lambda path: {"authorities": []}
        )
        self.patcher.setattr(diagnostics, "location_gated", lambda: True)
        self.output = []

    def tearDown(self):
        self.patcher.restore()

    def _run(self, identity, status, networks):
        self.patcher.setattr(diagnostics, "location_identity", lambda: identity)
        self.patcher.setattr(diagnostics, "_authorization", lambda: (True, status))
        code = diagnostics.run(lambda: networks, self.output.append)
        return code, "".join(self.output)

    def test_visible_identifiers_ok(self):
        code, text = self._run(_ident(), 3, [_Net("Home", "00:11:22:33:44:55")])
        self.assertEqual(code, 0)
        self.assertIn("authorizedAlways (3)", text)
        self.assertIn("with BSSID: 1", text)
        self.assertIn("readable by locationd: yes", text)

    def test_not_an_app_points_at_framework_python(self):
        code, text = self._run(NOT_AN_APP, 0, [_Net(None, None)])
        self.assertEqual(code, 2)
        self.assertIn("bundle id:        (none: not an app)", text)
        self.assertIn("--no-managed-python", text)

    def test_app_in_home_folder(self):
        code, text = self._run(IN_HOME, 3, [_Net(None, None)])
        self.assertEqual(code, 2)
        self.assertIn("readable by locationd: no (cannot traverse /Users/me)", text)
        self.assertIn("outside your home folder", text)

    def test_unauthorized_bundle_asks_for_grant(self):
        code, text = self._run(_ident(bundle_id="com.apple.python3"), 0,
                               [_Net(None, None)])
        self.assertEqual(code, 2)
        self.assertIn("Grant Location Services to com.apple.python3", text)


class BlankScanWarningTests(unittest.TestCase):
    def test_not_an_app(self):
        text = diagnostics.blank_scan_warning(NOT_AN_APP, True)
        self.assertIn("is not an app bundle", text)
        self.assertIn("--no-managed-python", text)

    def test_unsigned_bundle(self):
        text = diagnostics.blank_scan_warning(UNSIGNED, True)
        self.assertIn("code signature (identifier -)", text)

    def test_bundle_in_home(self):
        text = diagnostics.blank_scan_warning(IN_HOME, True)
        self.assertIn("inside /Users/me", text)

    def test_app_needs_grant(self):
        text = diagnostics.blank_scan_warning(_ident(), True)
        self.assertIn("allow Location Services for org.python.python", text)

    def test_older_macos_does_not_blame_location(self):
        text = diagnostics.blank_scan_warning(NOT_AN_APP, False)
        self.assertIn("does not normally withhold", text)
        self.assertNotIn("Location Services", text)


class BlankIdentifierWarningTests(unittest.TestCase):
    def test_all_blank(self):
        records = [NetworkRecord(ssid=None, bssid="")]
        self.assertTrue(cli._all_identifiers_blank(records))

    def test_some_visible(self):
        records = [
            NetworkRecord(ssid=None, bssid=None),
            NetworkRecord(ssid="x", bssid=None),
        ]
        self.assertFalse(cli._all_identifiers_blank(records))

    def test_empty_scan_is_not_blank(self):
        self.assertFalse(cli._all_identifiers_blank([]))


if __name__ == "__main__":
    unittest.main()
