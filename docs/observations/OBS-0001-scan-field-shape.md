# OBS-0001 - Initial airport/CoreWLAN scan field shape

- Status: draft
- Confidence: hypothesis
- Field/selectors: ssid, bssid, rssiValue, wlanChannel.channelNumber, fastestSupportedPHYMode, countryCode, security text
- First observed: 2026-07-28
- Last verified: 2026-07-28

## Environment

- macOS version/build: 27.0 / 26A5388g (local)
- Hardware/architecture: Apple Silicon
- Python: 3.9.6
- PyObjC: from local uv dev environment
- Interface: en0
- Apple command path: missing locally, remote reference required for differential

## Controlled change

No intentional RF-side change. This observation captures baseline field shape and parser behavior.

## Evidence

| Capture | Raw decimal | Raw hexadecimal | Apple tag/output | Notes |
|---|---:|---:|---|---|
| Local configure_mac sample RSSI (example) | -42 | n/a | RSSI | Matches integer shape and sign |
| Local configure_mac sample channel (example) | 149 | 0x95 | CHANNEL | Numeric channel value |
| Local configure_mac sample PHY mode threshold | 4+ => HT=Y | 0x04+ | HT | Derived, not direct Apple evidence yet |

## Candidate interpretation

- Mapping rule: output columns map directly to CoreWLAN scalar methods for SSID, BSSID, RSSI, channel, and country.
- Security is currently mapped by CoreWLAN textual representation only.
- Confidence remains hypothesis pending same-time differential capture against Apple output.

## Counterexamples and uncertainty

- On this host, BSSID may be empty and a location warning is emitted by the sample script.
- Local Apple airport executable is absent, so direct local parity cannot be asserted.
- Remote differential capture now exists in sanitized fixtures, but BSSID remains null in CoreWLAN sample output on 10.15.

## Tests

- Fixture: tests/fixtures/scans/airport_s_sample_sanitized.txt
- Fixture: tests/fixtures/scans/configure_mac_sample_sanitized.txt
- Unit test: tests/unit/test_parse.py
- Unit test: tests/unit/test_match_and_report.py
- Unit test: tests/unit/test_probe_mapping.py
