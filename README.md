# Airport CLI Replica

Clean-room Python reimplementation of the historical macOS `airport` Wi-Fi scan output using CoreWLAN through PyObjC.

This bootstrap repository intentionally separates:

- CoreWLAN acquisition;
- raw-value preservation;
- bit-field interpretation;
- exact output formatting;
- reference-command differential testing.

Read [`instructions.md`](instructions.md) before development.

> **Helping with testing on an older Mac?** Follow
> [Collecting Wi-Fi evidence from your Mac](docs/collecting-evidence.md).
> It needs no checkout or install, just the `airport-scan.pyz` file you
> were sent.

## Install and run (end-user)

Run directly from this checkout with `uvx`. On macOS 13 and later, pass
`--no-managed-python` so SSIDs and BSSIDs are not withheld (see
[Location Services](#location-services-behavior)):

```sh
uvx --no-managed-python --from . airport-scan
```

Install into an isolated environment with `pipx`:

```sh
pipx install .
airport-scan
```

Once this repository has a public URL, run without cloning:

```sh
uvx --no-managed-python --from git+https://github.com/TODO/airport-cli-replica airport-scan
pipx install git+https://github.com/TODO/airport-cli-replica
```

JSON output:

```sh
airport-scan --json
```

Scan a specific interface:

```sh
airport-scan --interface en0
```

Security reverse-engineering mode (includes securityMode/securityType/phyMode and bit positions):

```sh
airport-scan --security-debug
```

## Location Services behavior

From macOS 13 (BSSIDs) and macOS 14 (SSIDs), CoreWLAN returns blank values
unless the calling process holds Location Services authorization. Older macOS
versions are unaffected, and any Python works there.

macOS decides from the **running binary**, not from what the process reports
about itself. A Python can be authorized only when all three hold:

1. the running binary is an app's main executable
   (`X.app/Contents/MacOS/…`). Framework builds qualify: their `bin/python3`
   relaunches as `Python.app`;
2. it is signed with that app's bundle id as signing identifier (ad-hoc
   signing is enough);
3. Location Services can read it: no folder above it may be closed to other
   users. Home folders are, so an app under `/Users/<you>` never works.

| Python | App bundle | SSID/BSSID on macOS 13+ |
|---|---|---|
| python.org installer | `org.python.python` | yes, once allowed |
| Homebrew `python@3.x` | `org.python.python` | yes, once allowed |
| Command Line Tools (`/usr/bin/python3`) | `com.apple.python3` | yes, once allowed |
| Xcode.app's bundled Python | `com.apple.python3` | BSSIDs stay redacted |
| uv-managed (python-build-standalone) | none | no, as installed ([details](https://github.com/thewade/pbs734-app-bundle)) |

The signature type is not what decides this: Homebrew's ad-hoc-signed Python
works because it runs as `Python.app`.

The signature does decide how long a grant lasts. macOS stores each grant
with the app's designated requirement (visible in
`/var/db/locationd/clients.plist`):

- **Homebrew** is ad-hoc signed, so its stored requirement is the exact
  binary's hash (`cdhash H"…"`). A `brew upgrade` that updates Python will
  probably reset the grant (the reset on a binary change was verified with
  test bundles, not with an actual upgrade), and scans go blank until you
  allow it again; `airport-scan` warns when that happens.
- **Command Line Tools** (Apple): the stored requirement is
  `identifier "com.apple.python3" and anchor apple`, which a signed update
  still satisfies, so the grant should survive updates (requirement observed;
  no update tested). **python.org** (Developer ID) should behave the same way
  with an identifier + team requirement (inferred). Prefer them for long-term
  use.
- Homebrew and python.org both use the bundle id `org.python.python` with
  different signatures, so having both installed may make each reset the
  other's grant (untested).

`airport-scan` checks all three itself. When a live scan comes back with every
SSID and BSSID blank, it prints a warning to stderr naming the cause: not an
app, not signed as the app, unreadable by Location Services, or the app still
needs authorization. If the checks pass, it requests authorization through
CoreLocation and retries once. Allow the prompt for "Python", or enable it
under System Settings > Privacy & Security > Location Services. If a check
fails, it skips the request, since a grant could not take effect. Evidence
bundles record the result under `location_identity`.

This project sets `python-preference = "system"` under `[tool.uv]`. `uv run`,
`uv sync` and `./tools/run_scan.sh` then prefer installed Pythons and fall
back to uv-managed ones only when no system Python matches. `uvx` and
`uv tool` ignore project settings, so pass `--no-managed-python` there (or
set `UV_NO_MANAGED_PYTHON=1`) on macOS 13+.

Check the macOS version, the three identity checks, the signature,
authorization and a live scan:

```sh
uv run airport-scan --location-diagnostics
uvx --no-managed-python --from . airport-scan --location-diagnostics
```

It exits 0 when scans expose BSSIDs and 2 when they do not.

## Local quick scan

Run a scan and print airport-style output:

```sh
./tools/run_scan.sh
```

JSON output:

```sh
./tools/run_scan.sh --json
```

Select an interface:

```sh
./tools/run_scan.sh --interface en0
```

## Development

```sh
uv sync --group dev
uv run python tools/check_py26_compat.py src/airport_repl
uv run pytest
uv run ruff check src tests tools
```

## Python 2.7

`uv` cannot provide Python 2, so build 2.7 with pyenv once and run the same unit tests with it:

```sh
pyenv install 2.7.18
./tools/run_py27_tests.sh
```

CI runs the same script in the `python:2.7.18-slim` container.

## Developing without the Apple `airport` command

Replay a saved raw CoreWLAN capture instead of scanning:

```sh
uv run airport-scan --replay tests/fixtures/captures/synthetic_replay.json
```

Record a capture from a live scan (contains real SSIDs/BSSIDs) and sanitize it before committing:

```sh
uv run airport-scan --save-capture captures/private/scan.json
uv run python tools/sanitize_capture.py captures/private/scan.json tests/fixtures/captures/scan_sanitized.json
```

Exact output is pinned by golden files in `tests/golden/`, taken from real `airport -s` output.

Or sanitize while saving: `--save-capture PATH --sanitize`.

## Collecting evidence on other Macs

Step-by-step instructions for the person running the collection, written
for non-developers, are in
[docs/collecting-evidence.md](docs/collecting-evidence.md). Send them that
link together with `dist/airport-scan.pyz` (built as shown below). This
section is the maintainer reference.

`--collect-evidence DIR` gathers everything needed to analyze a Mac later,
offline. It writes a new bundle directory inside `DIR` and prints its path:

| File | Contents |
|---|---|
| `airport_s.before.txt`, `airport_s.after.txt` | Apple `airport -s`, run immediately before and after the CoreWLAN scan (when the command exists). If the two differ, the networks changed during the capture. |
| `capture.json` | Raw CoreWLAN capture; replay it with `--replay` |
| `airport_repl.txt` | This project's rendering of `capture.json` |
| `system_profiler_airport.txt` | Wi-Fi card, firmware and supported modes (unsanitized only) |
| `metadata.json` | macOS version and build, hardware model, Python, PyObjC, interface, Location Services state, and the status, timing and error of each step |
| `errors.txt` | Tracebacks and command failures, if any |

A failed step (no PyObjC, a selector missing on that macOS) is recorded and
collection continues, because the failure is evidence too. Exit status is 0
when every step succeeded, 3 when the bundle was written but a step failed,
and 1 when no bundle could be written.

Bundles are unsanitized by default. They contain real SSIDs and BSSIDs, and
the capture keeps each network's whole `scanRecord` and raw information
elements (hex) under `private`. `--sanitize` replaces SSIDs and BSSIDs with
the same pseudonyms in every file of the bundle, keeps `airport -s` column
widths and BSSID octet style, and leaves out `private`, the system profiler
report, the host name and home-directory paths. Review a sanitized bundle
before sharing it. `--note TEXT` records what was changed for a controlled
experiment, and `--archive` also writes a `.tar.gz`.

Nothing needs installing on the target Mac. Build a single-file zipapp and
copy it over:

```sh
python3 tools/build_pyz.py              # writes dist/airport-scan.pyz
# on the target Mac, macOS 10.7-12.2 (Apple's Python 2.7 includes PyObjC):
/usr/bin/python2.7 airport-scan.pyz --collect-evidence ~/Desktop --archive
```

Use the absolute interpreter path: a Homebrew or pyenv `python2.7` usually
lacks PyObjC. macOS 12.3 and later have no Python 2; use `/usr/bin/python3`
after `pip install --user pyobjc-framework-CoreWLAN` (see the guide).

Over SSH, this builds the zipapp, collects on the remote Mac and copies the
bundle into `captures/private/evidence/`:

```sh
PYTHON=python2.7 tools/collect_evidence_over_ssh.sh user@old-mac --note "baseline"
```

The names and repository URLs are placeholders until the public project is created.
