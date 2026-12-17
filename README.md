# Airport CLI Replica

Clean-room Python reimplementation of the historical macOS `airport` Wi-Fi scan output using CoreWLAN through PyObjC.

This bootstrap repository intentionally separates:

- CoreWLAN acquisition;
- raw-value preservation;
- bit-field interpretation;
- exact output formatting;
- reference-command differential testing.

Read [`instructions.md`](instructions.md) before development.

## Install and run (end-user)

Run directly from this checkout with `uvx`:

```sh
uvx --from . airport-scan
```

Install into an isolated environment with `pipx`:

```sh
pipx install .
airport-scan
```

Once this repository has a public URL, run without cloning:

```sh
uvx --from git+https://github.com/TODO/airport-cli-replica airport-scan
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

On newer macOS versions, Wi-Fi scans may return blank SSID/BSSID fields until
Location Services permission is granted to the Python runtime used by the tool.

When scan results look permission-blocked, `airport-scan` now attempts a
CoreLocation authorization trigger and then retries the scan once.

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

The names and repository URLs are placeholders until the public project is created.
