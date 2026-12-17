# OBS-0002 - Apple security text vs CoreWLAN security text shape

- Status: draft
- Confidence: supported
- Field/selectors: airport SECURITY column, CoreWLAN security text from CWNetwork string
- First observed: 2026-07-28
- Last verified: 2026-07-28

## Environment

- macOS version/build: 10.15.8 / 19H2036
- Hardware/architecture: remote Intel Mac (wades-mbp)
- Python: 3.8.2 for Apple capture context, 2.7.16 for CoreWLAN sample execution
- PyObjC: available for Python 2.7 on host
- Interface: en0
- Apple command path: /usr/local/bin/airport

## Controlled change

No deliberate RF-side change. Captures were run back-to-back over SSH.

## Evidence

| Capture | Raw decimal | Raw hexadecimal | Apple tag/output | Notes |
|---|---:|---:|---|---|
| remote airport row (NET_ALPHA) | -26 RSSI | n/a | WPA2(PSK,SAE/AES/AES) | Apple includes auth/unicast/group details |
| remote CoreWLAN row (NET_ALPHA) | -26 RSSI | n/a | WPA2/WPA3 Personal | CoreWLAN sample emits coarser category |
| remote CoreWLAN warning | n/a | n/a | BSSID null warning | 10.15 behavior aligns with known null BSSID window |

## Candidate interpretation

- Airport SECURITY appears richer and likely composed from lower-level auth/cipher inputs.
- CoreWLAN sample `security=...` text is a category-level label and cannot yet fully reproduce Apple text.
- Mapping is deterministic for currently known columns (SSID, RSSI, channel, HT, CC), while SECURITY remains partially mapped.

## Counterexamples and uncertainty

- CoreWLAN sample uses Python 2.7 environment on this host and may not expose the same fields as other runtimes.
- BSSID is absent in the CoreWLAN sample output for this OS generation.
- No integer security flag extraction has been confirmed from this run yet.

## Follow-up

- OBS-0003 (2026-12-17) builds the SECURITY label from the RSN/WPA elements in `scanRecord`. It withdraws the integer-bit heuristic that had been attributed to this observation, which recorded no integers.

## Tests

- Fixture: tests/fixtures/scans/remote_2026-07-28_airport_sanitized.txt
- Fixture: tests/fixtures/scans/remote_2026-07-28_configure_mac_sanitized.txt
- Fixture: tests/fixtures/scans/remote_2026-07-28_metadata.json
- Unit test: tests/unit/test_remote_fixture_pipeline.py
