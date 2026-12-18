from __future__ import absolute_import

import stat
import unittest

from airport_repl import identity

HOMEBREW = (
    "/opt/homebrew/Cellar/python@3.14/3.14.3_1/Frameworks/Python.framework/"
    "Versions/3.14/Resources/Python.app/Contents/MacOS/Python"
)
UV_MANAGED = "/Users/me/.local/share/uv/python/cpython-3.12.13/bin/python3.12"
SHARED_APP = "/Users/Shared/pbs/Python.app"
SHARED_BINARY = SHARED_APP + "/Contents/MacOS/python3.12"
HOME_BINARY = "/Users/me/pbs/Python.app/Contents/MacOS/python3.12"

BOUND_OUTPUT = """Identifier=org.python.python
CodeDirectory v=20400 size=298 flags=0x2(adhoc) hashes=3+3 location=embedded
Signature=adhoc
Info.plist entries=22
TeamIdentifier=not set
"""

LINKER_OUTPUT = """Identifier=-
CodeDirectory v=20400 size=140104 flags=0x20002(adhoc,linker-signed) hashes=4375+0
Signature=adhoc
Info.plist=not bound
TeamIdentifier=not set
"""


class _Stat(object):
    def __init__(self, mode):
        self.st_mode = mode


def _stat_home_closed(path):
    # /Users/me is drwxr-x--- like a default macOS home folder.
    if path == "/Users/me":
        return _Stat(stat.S_IFDIR | 0o750)
    return _Stat(stat.S_IFDIR | 0o755)


def _identity(binary, bundle_id=None, executable=None, signing_id="-",
              plist_bound=False, codesign_error=False):
    def codesign(path):
        if codesign_error:
            return {"error": "no codesign", "authorities": []}
        return {"Identifier": signing_id, "plist_bound": plist_bound,
                "authorities": []}

    def info_plist(app):
        if bundle_id is None:
            return {}
        return {"CFBundleIdentifier": bundle_id,
                "CFBundleExecutable": executable or binary.rsplit("/", 1)[1]}

    def blocker(path):
        return identity.locationd_blocker(path, stat_func=_stat_home_closed)

    return identity.location_identity(
        binary, codesign=codesign, info_plist=info_plist, blocker=blocker
    )


class CodesignParsingTests(unittest.TestCase):
    def test_bound_plist(self):
        summary = identity.parse_codesign_output(BOUND_OUTPUT)
        self.assertEqual(summary["Identifier"], "org.python.python")
        self.assertTrue(summary["plist_bound"])

    def test_linker_signed(self):
        summary = identity.parse_codesign_output(LINKER_OUTPUT)
        self.assertEqual(summary["Identifier"], "-")
        self.assertFalse(summary["plist_bound"])
        self.assertEqual(summary["flags"], "0x20002(adhoc,linker-signed)")


class EnclosingAppTests(unittest.TestCase):
    def test_main_executable(self):
        self.assertEqual(identity.enclosing_app(SHARED_BINARY), SHARED_APP)

    def test_not_in_bundle(self):
        self.assertIsNone(identity.enclosing_app(UV_MANAGED))

    def test_nested_path_is_not_main_executable(self):
        self.assertIsNone(
            identity.enclosing_app(SHARED_APP + "/Contents/MacOS/sub/python")
        )

    def test_requires_app_suffix(self):
        self.assertIsNone(identity.enclosing_app("/x/Thing/Contents/MacOS/py"))


class LocationdBlockerTests(unittest.TestCase):
    def test_home_folder_blocks(self):
        self.assertEqual(
            identity.locationd_blocker(HOME_BINARY, stat_func=_stat_home_closed),
            "/Users/me",
        )

    def test_shared_is_readable(self):
        self.assertIsNone(
            identity.locationd_blocker(SHARED_BINARY, stat_func=_stat_home_closed)
        )


class LocationIdentityTests(unittest.TestCase):
    def test_signed_app_outside_home_has_no_problems(self):
        result = _identity(HOMEBREW, "org.python.python",
                           signing_id="org.python.python", plist_bound=True)
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["bundle_id"], "org.python.python")

    def test_uv_managed_is_not_an_app_and_unreadable(self):
        result = _identity(UV_MANAGED)
        self.assertEqual(
            result["problems"],
            [identity.NOT_AN_APP, identity.UNREADABLE_BY_LOCATIOND],
        )

    def test_unsigned_bundle(self):
        result = _identity(SHARED_BINARY, "dev.example.py")
        self.assertEqual(result["problems"], [identity.NOT_SIGNED_AS_APP])

    def test_signed_but_plist_not_bound(self):
        result = _identity(SHARED_BINARY, "dev.example.py",
                           signing_id="dev.example.py", plist_bound=False)
        self.assertEqual(result["problems"], [identity.NOT_SIGNED_AS_APP])

    def test_signed_bundle_in_home(self):
        result = _identity(HOME_BINARY, "dev.example.py",
                           signing_id="dev.example.py", plist_bound=True)
        self.assertEqual(result["problems"], [identity.UNREADABLE_BY_LOCATIOND])
        self.assertEqual(result["blocked_at"], "/Users/me")

    def test_executable_name_must_match_plist(self):
        result = _identity(SHARED_BINARY, "dev.example.py", executable="Python",
                           signing_id="dev.example.py", plist_bound=True)
        self.assertIn(identity.NOT_AN_APP, result["problems"])

    def test_missing_codesign_does_not_claim_unsigned(self):
        result = _identity(SHARED_BINARY, "dev.example.py", codesign_error=True)
        self.assertEqual(result["problems"], [])

    def test_scrub_identity(self):
        result = _identity(HOME_BINARY, "dev.example.py",
                           signing_id="dev.example.py", plist_bound=True)
        scrubbed = identity.scrub_identity(
            result, lambda text: text and text.replace("/Users/me", "~")
        )
        self.assertEqual(scrubbed["blocked_at"], "~")
        self.assertTrue(scrubbed["binary"].startswith("~/pbs/"))
        self.assertEqual(result["blocked_at"], "/Users/me")


if __name__ == "__main__":
    unittest.main()
