# Architecture

The dependency direction is:

```text
cli -> corewlan -> model
cli -> formatter -> model
probe -> corewlan
probe -> parse -> match -> report
system_airport -> subprocess compatibility helper
capture -> corewlan (records_from_networks) -> model
flags -> no platform dependencies
corewlan -> interpret -> flags
```

`capture.py` saves raw CWNetwork selector values as JSON and replays them as stand-in objects, so live scans and replays share `corewlan.records_from_networks`.

`interpret.py` turns raw values (RSN/WPA suites, channel width) into Apple-style SECURITY and CHANNEL labels. It is pure Python, and every table entry cites an observation.

CoreWLAN objects must not leak into formatting. Formatting must be testable on Linux without PyObjC.

Evidence collection for the first vertical slice uses text parsers and matchers:

- `parse.py` parses `airport -s` and `configure_mac_device.py --method get_available_networks` output.
- `match.py` aligns records by `(SSID, BSSID)` first, then by `SSID` with nearest RSSI.
- `report.py` renders an initial mapping table that keeps unexplained fields visible.
