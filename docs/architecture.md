# Architecture

The dependency direction is:

```text
cli -> corewlan -> model
cli -> formatter -> model
probe -> corewlan
probe -> parse -> match -> report
system_airport -> subprocess compatibility helper
flags -> no platform dependencies
```

CoreWLAN objects must not leak into formatting. Formatting must be testable on Linux without PyObjC.

Evidence collection for the first vertical slice uses text parsers and matchers:

- `parse.py` parses `airport -s` and `configure_mac_device.py --method get_available_networks` output.
- `match.py` aligns records by `(SSID, BSSID)` first, then by `SSID` with nearest RSSI.
- `report.py` renders an initial mapping table that keeps unexplained fields visible.
