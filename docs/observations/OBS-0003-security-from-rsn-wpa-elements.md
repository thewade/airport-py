# OBS-0003 - SECURITY column from the RSN/WPA elements in scanRecord

- Status: draft
- Confidence: strong for PSK, SAE, AES and the `WPA2(auth/unicast/group)` shape; tentative for 802.1x, TKIP, WPA-before-WPA2 order, SAE-only labelled `WPA2`, `NONE`/`WEP`, and the `securityType` bit table
- Field/selectors: `CWNetwork.scanRecord` (private) keys `RSN_IE`, `WPA_IE`, `CAPABILITIES`; `CWNetwork.securityType`, `securityMode` (private); CoreWLAN description `security=...`
- First observed: 2026-12-17
- Last verified: 2026-12-17

## Environment

- macOS version/build: 27.2.1 / 26B131
- Hardware/architecture: Mac16,12, arm64
- Python: 3.14.3 (Homebrew framework build, authorized for Location Services)
- PyObjC: 13.1
- Interface: en0
- Apple command path: none (the `airport` command is absent on this macOS)

## Controlled change

None. Twelve back-to-back scans of the same RF environment. Networks with
different security configurations were compared with one another.

## Evidence

`scanRecord` returns a dictionary that holds the parsed 802.11 elements. Its
`RSN_IE` and `WPA_IE` entries give the AKM suites (`IE_KEY_*_AUTHSELS`),
pairwise ciphers (`IE_KEY_*_UCIPHERS`) and group cipher (`IE_KEY_*_MCIPHER`)
as IEEE 802.11 suite numbers (OUI 00-0F-AC). These are the three parts of
Apple's `SECURITY (auth/unicast/group)` column.

| CoreWLAN description | securityType | hex | securityMode | RSN akm / unicast / group | WPA element | Label produced |
|---|---:|---:|---:|---|---|---|
| Open | 2 | `0x0002` | 0 | absent | absent | `NONE` (capability privacy bit clear) |
| WPA2 Personal | 128 | `0x0080` | 3 | [2] / [4] / 4 | absent | `WPA2(PSK/AES/AES)` |
| WPA/WPA2 Personal | 192 | `0x00c0` | 3 | [2] / [4,2] / 2 | **absent** | `WPA2(PSK/AES,TKIP/TKIP)` |
| WPA2 Enterprise | 2048 | `0x0800` | 6 | [1] / [4] / 4 | absent | `WPA2(802.1x/AES/AES)` |
| WPA/WPA2 Enterprise | 3072 | `0x0c00` | 6 | [1] / [4,2] / 2 | [1] / [4,2] / 2 | `WPA(802.1x/AES,TKIP/TKIP) WPA2(802.1x/AES,TKIP/TKIP)` |
| WPA3 Personal | 4096 | `0x1000` | none | [8] / [4] / 4 | absent | `WPA2(SAE/AES/AES)` |
| WPA3 Personal | 4096 | `0x1000` | none | [8,24] / [9,4] / 4 | absent | `WPA2(SAE,24/9,AES/AES)` |
| WPA2/WPA3 Personal | 4224 | `0x1080` | 3 | [2,8] / [4] / 4 | absent | `WPA2(PSK,SAE/AES/AES)` |

`CAPABILITIES` is the 802.11 Capability Information field. Its Privacy bit
(`0x0010`) was set on every protected network and clear on the open one
(`0x0421`).

Link to Apple output: the macOS 10.15.8 `airport -s` capture (OBS-0002)
printed `WPA2(PSK,SAE/AES/AES)` for networks that CoreWLAN called
"WPA2/WPA3 Personal" and `WPA2(PSK/AES/AES)` for "WPA2 Personal". Here those
same CoreWLAN categories carry RSN suites [2,8]/[4]/4 and [2]/[4]/4. That
gives AKM 2 = `PSK`, AKM 8 = `SAE` and cipher 4 = `AES`, all of which agree
with the IEEE suite definitions. The suites are listed in element order and
joined with commas.

## Candidate interpretation

- An RSN element renders as `WPA2(<akm>/<unicast>/<group>)` and a WPA element as `WPA(...)`. When both are present the WPA part comes first, separated by a space.
- Suites with no Apple spelling on record render as their decimal number (for example AKM 24, SAE-ext-key, and cipher 9, GCMP-256), with confidence `unknown`.
- With neither element present, the label is `WEP` if the Privacy bit is set and `NONE` otherwise.
- Without a scan record (older captures, possibly older macOS), the label falls back to the CoreWLAN description category (OBS-0002 mapping, tentative).
- `securityType` behaves as a bit set, one bit per offered security class: 0x2 open, 0x40 WPA Personal, 0x80 WPA2 Personal, 0x400 WPA Enterprise, 0x800 WPA2 Enterprise, 0x1000 WPA3 Personal. It is recorded as `SECURITY_TYPE_RULES` in `flags.py` for diagnostics only.

## Withdrawn

The earlier heuristic "bit 0x1000 means `WPA2(PSK,SAE/AES/AES)`" was never
backed by integer evidence. It is contradicted here: 0x1000 alone is
WPA3-only (SAE), and transition networks are 0x1080. That heuristic has been
removed.

## Counterexamples and uncertainty

- No Apple `airport` output exists for this macOS, and no network has yet been captured with both its `scanRecord` and Apple output. The 802.1x and TKIP spellings, the `WPA(...) WPA2(...)` order, and `WEP` follow widely published `airport -s` output and have not been observed here.
- Apple's label for SAE-only (WPA3) networks is unknown: `airport` predates them on most systems. `WPA2(SAE/...)` follows the transition case, where Apple used `WPA2` for an RSN element that includes SAE.
- The `WPA/WPA2 Personal` (192) networks have no `WPA_IE` in `scanRecord`, although `securityType` sets the WPA bit and the group cipher is TKIP. Apple may have printed a `WPA(...)` part for these.
- Whether `scanRecord` and these keys exist on macOS 10.15 or earlier has not been checked.

## Tests

- Fixture: tests/fixtures/captures/local_2026-12-17_27.2.1_sanitized.json
- Unit test: tests/unit/test_interpret.py
- Unit test: tests/unit/test_corewlan.py (ScanRecordTests, SecurityTypeDecodeTests)
