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

macOS can only authorize (and prompt) a Python that runs as an **app bundle**.
Framework builds do: their `bin/python3` relaunches as `Python.app`.

| Python | App bundle | SSID/BSSID on macOS 13+ |
|---|---|---|
| python.org installer | `org.python.python` | yes, once allowed |
| Homebrew `python@3.x` | `org.python.python` | yes, once allowed |
| Command Line Tools (`/usr/bin/python3`) | `com.apple.python3` | yes, once allowed |
| Xcode.app's bundled Python | `com.apple.python3` | BSSIDs stay redacted |
| uv-managed (python-build-standalone) | none | never; cannot be authorized |

The signature type is not what decides this: Homebrew's ad-hoc-signed Python
works because it runs as `Python.app`.

`airport-scan` checks this itself. When a live scan comes back with every
SSID and BSSID blank, it prints a warning to stderr naming the cause: either
the Python is not an app, or the app still needs authorization. On an app
Python it requests authorization through CoreLocation and retries once. Allow
the prompt for "Python", or enable it under System Settings > Privacy &
Security > Location Services. On a non-app Python it skips the request, since
macOS cannot show one.

This project sets `python-preference = "system"` under `[tool.uv]`. `uv run`,
`uv sync` and `./tools/run_scan.sh` then prefer installed Pythons and fall
back to uv-managed ones only when no system Python matches. `uvx` and
`uv tool` ignore project settings, so pass `--no-managed-python` there (or
set `UV_NO_MANAGED_PYTHON=1`) on macOS 13+.

Check the macOS version, interpreter, signature, authorization and a live
scan:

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

The names and repository URLs are placeholders until the public project is created.
