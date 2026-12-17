# Reverse-engineering notes

Use controlled comparisons and preserve raw values. Never encode a label from a single unexplained sample.

Useful derived values include:

```text
changed_bits = value_a XOR value_b
set_bits     = value & ((1 << width) - 1)
unknown_bits = value & ~known_mask & ((1 << width) - 1)
```

A changed bit is a candidate, not proof. Test it against all existing observations and counterexamples.

## First vertical slice status

- Acquisition is integrated in `corewlan.py` using CoreWLAN through PyObjC.
- Parsing exists for both Apple table output and configure_mac sample table output.
- Matching aligns by SSID+BSSID first, then SSID-only when BSSID is unavailable.
- Mapping report output includes an explicit `UNEXPLAINED` column so unknown meanings stay visible.

Current confirmed mappings from observed output shape:

- `SSID` <-> `ssid()` string
- `BSSID` <-> `bssid()` string when available
- `RSSI` <-> `rssiValue()` integer
- `CHANNEL` <-> `wlanChannel().channelNumber()`
- `HT` <-> derived from `fastestSupportedPHYMode() >= 4`
- `CC` <-> `countryCode()` with `--` fallback
- `SECURITY` <-> RSN/WPA element suites from `scanRecord` (OBS-0003); CoreWLAN `security=...` text is the fallback
- `CHANNEL` suffix `,+1`/`,-1` <-> 40 MHz width and direction (OBS-0004)

Unresolved:

- `securityType` bits have a tentative table (OBS-0003); `securityMode`, `phyMode` and `CHANNEL_FLAGS` remain uninterpreted and are preserved as raw integers.
- Remote captures currently match by SSID because CoreWLAN BSSID is null on macOS 10.15 in the sample output.
