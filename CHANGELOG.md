# Changelog

## Unreleased

- Initial repository bootstrap.
- Minimum runtime is now Python 2.7; all unit tests are `unittest.TestCase` classes and run on Python 2.7 (`tools/run_py27_tests.sh`, CI container job).
- Table output matches Apple `airport -s` layout from the macOS 10.15.8 capture (right-aligned SSID, left-aligned RSSI, `SECURITY (auth/unicast/group)` header), pinned by a golden test.
- Added raw CoreWLAN captures: `--save-capture`, `--replay`, and `tools/sanitize_capture.py`.
- Raw record data now includes `channel_width` and `channel_band`.
- CLI writes UTF-8 explicitly on Python 2 so non-ASCII SSIDs survive piped output.
- Location Services: on macOS 13+ only app-bundle (framework) Pythons can be authorized to see SSIDs/BSSIDs. uv now prefers system Pythons (`[tool.uv] python-preference = "system"`). `airport-scan` checks whether its Python is an app and, if not, skips the futile authorization request and says so. `uvx` users on macOS 13+ should pass `--no-managed-python`.
- The CoreLocation authorization request now works without `pyobjc-framework-CoreLocation` (it loads the framework through pyobjc-core) and runs the run loop, so the prompt and the real authorization status can arrive.
- SECURITY is built from the RSN/WPA elements of the scan record (auth/unicast/group suites), so it covers WPA3, Enterprise, mixed WPA/WPA2, TKIP and open networks. The unsupported `securityType` bit heuristic is gone; those bits now have a tentative diagnostic table (OBS-0003).
- CHANNEL prints 40 MHz channels as `N,+1`/`N,-1`, as Apple did (OBS-0004). `NetworkRecord.channel` is now that text; the number is in `raw["channel_number"]`.
- Captures record an allowlisted, non-identifying subset of the scan record. Added a sanitized macOS 27.2.1 capture fixture.
- Added `--location-diagnostics`, and a stderr warning when every SSID and BSSID in a live scan is blank that names the cause.
- Added `--collect-evidence DIR`: an evidence bundle with Apple `airport -s` before and after a CoreWLAN capture, this project's rendering, host metadata and per-step status. Unsanitized captures keep the whole `scanRecord` and raw IEs (NSData now becomes hex). `--sanitize` (also for `--save-capture`) uses one pseudonym map for the capture and the `airport -s` text. Added `tools/build_pyz.py` (single-file zipapp, builds and runs on Python 2.7) and `tools/collect_evidence_over_ssh.sh`. `/usr/local/bin/airport` is now searched for the Apple command.
- Location Services checks now inspect the running binary (app bundle, signed as that app, readable by Location Services) instead of `NSBundle.mainBundle()`, which misreported venvs symlinked into an app and bundles that could never be authorized. The warnings, `--location-diagnostics` and the prompt decision use it; evidence bundles add `location_identity`.
