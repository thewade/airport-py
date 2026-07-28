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
```

## Legacy smoke test

```sh
python2.6 -m compileall -q src tests
PYTHONPATH=src python2.6 tests/legacy_runner.py
```

The names and repository URLs are placeholders until the public project is created.
