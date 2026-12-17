# OBS-0004 - CHANNEL suffix for 40 MHz channels

- Status: draft
- Confidence: strong for `N,+1`/`N,-1` on 40 MHz; tentative for printing only the primary channel at 20/80/160 MHz
- Field/selectors: `CWChannel.channelNumber`, `CWChannel.channelWidth` (public); `channelWidth={40MHz(-1)}` in the CWNetwork/CWChannel description; `scanRecord` `CHANNEL_FLAGS` (private)
- First observed: 2026-07-28 (Apple output), 2026-12-17 (CoreWLAN values)
- Last verified: 2026-12-17

## Environment

- Apple output: macOS 10.15.8 / 19H2036, Intel, `/usr/local/bin/airport` (OBS-0002 capture)
- CoreWLAN values: macOS 27.2.1 / 26B131, Mac16,12 arm64, Python 3.14.3, PyObjC 13.1, en0

## Controlled change

None.

## Evidence

Apple `airport -s` on 10.15.8 printed `48,-1` and `9,-1`. CoreWLAN on the
same host reported channels 48 and 9 without width information. Every other
row printed a bare number, including 5 GHz channels such as 124, 136 and 153.

Channel 48 can only be the upper half of the 44+48 40 MHz pair, so `-1`
means the secondary channel is below the primary.

On macOS 27.2.1 the CoreWLAN description spells out the direction for 40 MHz
channels. Values from these scans:

| Description width | channelWidth | CHANNEL_FLAGS | Band |
|---|---:|---:|---|
| `20MHz` | 1 | `0x000a` | 2.4 GHz |
| `20MHz` | 1 | `0x0012` | 5 GHz |
| `40MHz(-1)` | 2 | `0x000c` | 2.4 GHz |
| `80MHz` | 3 | `0x0410` | 5 GHz |
| `80MHz`, DFS | 3 | `0x0510` | 5 GHz |
| `160MHz` | 4 | `0x2800` | 6 GHz |

The flags are consistent with 0x2 = 20 MHz, 0x4 = 40 MHz, 0x8 = 2.4 GHz,
0x10 = 5 GHz, 0x100 = DFS, 0x400 = 80 MHz, 0x800 = 160 MHz and 0x2000 = 6 GHz.
No flag for the extension direction can be identified yet, because only
`-1` has been seen.

## Candidate interpretation

- At 40 MHz, print `<primary>,<+1|-1>`, with the direction read from the description. If the description has no direction, print the bare number (confidence `unknown`).
- At any other width, print the bare primary channel number (tentative: the 10.15 5 GHz rows were probably 80 MHz, but their width was not captured).

## Counterexamples and uncertainty

- No `+1` sample yet, and no 40 MHz sample on 5 GHz from CoreWLAN.
- Whether older macOS descriptions include the `(±1)` direction is unknown. If they don't, 40 MHz channels on those systems render without the suffix.
- The CHANNEL_FLAGS bit meanings are recorded here but not used.

## Tests

- Fixture: tests/fixtures/captures/local_2026-12-17_27.2.1_sanitized.json (`11,-1` row)
- Golden: tests/golden/remote_2026-07-28_10.15.8.expected.txt (`48,-1`, `9,-1`)
- Unit test: tests/unit/test_interpret.py (ChannelLabelTests, LocalCaptureReplayTests)
