# Changelog

## Unreleased

- Initial repository bootstrap.
- Minimum runtime is now Python 2.7; all unit tests are `unittest.TestCase` classes and run on Python 2.7 (`tools/run_py27_tests.sh`, CI container job).
- Table output matches Apple `airport -s` layout from the macOS 10.15.8 capture (right-aligned SSID, left-aligned RSSI, `SECURITY (auth/unicast/group)` header), pinned by a golden test.
- Added raw CoreWLAN captures: `--save-capture`, `--replay`, and `tools/sanitize_capture.py`.
- Raw record data now includes `channel_width` and `channel_band`.
- CLI writes UTF-8 explicitly on Python 2 so non-ASCII SSIDs survive piped output.
