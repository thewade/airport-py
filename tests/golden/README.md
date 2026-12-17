# Golden output fixtures

Store sanitized normalized input and exact expected output in paired files.
Golden files must be reviewed; tests should not silently rewrite them.

Each case is a pair:

- `NAME.records.json`: normalized field values (`ssid`, `bssid`, `rssi`, `channel`, `ht`, `country_code`, `security` list);
- `NAME.expected.txt`: the exact Apple `airport -s` text for those records, byte for byte.

`tests/unit/test_golden.py` formats every `*.records.json` and compares it with the matching `.expected.txt`.

| Case | Source | macOS |
|---|---|---|
| `remote_2026-07-28_10.15.8` | `tests/fixtures/scans/remote_2026-07-28_airport_sanitized.txt` | 10.15.8 (19H2036) |
