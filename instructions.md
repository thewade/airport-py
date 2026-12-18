# Airport CLI reimplementation: development instructions

## 1. Mission

Build a clean-room Python reimplementation of the historical macOS `airport` scan output using public CoreWLAN APIs through PyObjC. The implementation should reproduce the observable command-line output as closely as practical across supported macOS releases, while preserving enough raw data to investigate undocumented integer fields and bit flags.

The project has five simultaneous goals:

1. **Output fidelity** — formatting, ordering, labels, blank values, and edge cases should match the reference command for the same scan as closely as possible.
2. **Legacy runtime support** — the installed runtime package must remain syntactically and semantically compatible with Python 2.7 (the current minimum; see "Python 2 source rules" for why the syntax rules stay stricter).
3. **Modern development ergonomics** — development, linting, testing, building, and publishing should work with `uv` and `pyproject.toml` on a current Python.
4. **Evidence-based reverse engineering** — undocumented meanings must be recorded as observations and hypotheses, not silently promoted to facts.
5. **Library compatibility with `airport-py`** — provide a drop-in replacement for the Python API of the [`airport-py`](https://pypi.org/project/airport-py/) package. That package wraps Apple's `airport` binary, which macOS 14.4 removed; this layer offers the same API on top of CoreWLAN. It keeps `import airport`, `airport.info()` and `airport.scan()` returning results with the same field names and string values. Implement it from the documented API only; do not copy that project's code.

## 2. Compatibility contract

### Runtime

The code under `src/airport_repl/` must support Python 2.7 and later. Runtime dependencies should be limited to:

- the Python standard library available in Python 2.7;
- PyObjC;
- the CoreWLAN framework exposed by the host macOS release.

Do not assume that current PyObjC can be installed on a legacy Mac. Prefer the PyObjC/CoreWLAN bridge already available on the target system, or document an OS-specific compatible PyObjC version after testing it on that exact system.

### Development host

Use a current Python supported by `uv`. The project metadata declares Python 2.7 runtime compatibility, but the `dev` dependency group is intentionally restricted to modern Python.

`uv` cannot install or run Python 2, so Python 2.7 comes from `pyenv install 2.7.18` locally and from the `python:2.7.18-slim` container in CI. `tools/run_py27_tests.sh` runs every unit test plus CLI replay smoke checks on 2.7; it needs only the standard library.

Without a Mac that has Apple's `airport` binary, develop against fixtures: golden files in `tests/golden/`, and raw CoreWLAN captures replayed with `airport-scan --replay CAPTURE`. On a Mac with working CoreWLAN, `airport-scan --save-capture captures/private/NAME.json` records a capture; sanitize it with `tools/sanitize_capture.py` before committing. To gather evidence from another Mac for offline analysis, use `airport-scan --collect-evidence DIR` (optionally `--sanitize`), run from the zipapp built by `tools/build_pyz.py` or through `tools/collect_evidence_over_ssh.sh`; see the README.

### Python 2 source rules

The target is Python 2.7, but these rules still follow the stricter Python 2.6 subset so that 2.6 support can be revisited without a rewrite. `tools/check_py26_compat.py` enforces them.

Files in `src/airport_repl/` must not use:

- f-strings;
- function or variable annotations;
- `async` / `await`;
- `pathlib`, `dataclasses`, `enum`, `typing`, or `subprocess.check_output`;
- dictionary or set comprehensions;
- set literals;
- keyword-only arguments;
- `yield from`;
- `argparse` (use `optparse` for the runtime CLI);
- `unittest` discovery features introduced after Python 2.6.

Also avoid relying on dictionary iteration order. All externally visible ordering must be explicit.

The compatibility checker in `tools/check_py26_compat.py` catches common mistakes, but the authoritative test is a real interpreter:

```sh
./tools/run_py27_tests.sh
```

Tests must be `unittest.TestCase` classes using only features in Python 2.7's `unittest`, and must not use pytest fixtures such as `monkeypatch` or `capsys`; use the helpers in `tests/unit/_support.py`. pytest runs the same classes on Python 3.

## 3. Packaging strategy

This repository deliberately has both:

- `pyproject.toml` for modern metadata, `uv`, current build frontends, and PyPI publishing;
- `setup.py` for old installers that ignore PEP 517/518 metadata.

Keep the package name, version, console-script entry point, and minimum Python version synchronized between these files. Build release artifacts on a modern supported Python; do not build releases on Python 2.

The initial distribution and command names are placeholders:

- distribution: `airport-cli-replica`;
- import package: `airport_repl`;
- development command: `airport-repl`.

Do not install a command named `airport` during development because it can shadow the Apple reference executable and invalidate differential tests. Decide whether to provide an `airport` alias only near the first stable release.

## 4. Architecture

Keep scanning, interpretation, and rendering separate.

### `corewlan.py`

Thin adapter around PyObjC/CoreWLAN. It should:

- select an interface;
- invoke the scan API appropriate for the host OS/PyObjC combination;
- return raw CoreWLAN network objects or a lossless normalized dictionary;
- contain compatibility branches for API spelling and selector differences;
- avoid assigning meanings to undocumented integer values.

This is where the supplied sample scan code should be integrated. Copy knowledge from `reference/`; do not import or execute files from that directory at runtime.

### `model.py`

Defines a small Python-2-compatible `NetworkRecord` object. It is the stable boundary between acquisition and presentation. Preserve both interpreted fields and raw values.

### `flags.py`

Contains the generic mask/rule engine and named decoder tables. A decoder rule should record:

- mask;
- expected masked value;
- output label;
- priority/order;
- confidence (`confirmed`, `strong`, `tentative`, or `unknown`);
- evidence identifier.

Never discard unknown bits. Emit or capture the residual mask so new observations can be correlated later.

### `formatter.py`

Owns exact text rendering only. It must not call CoreWLAN or infer security types. Golden tests should cover:

- column widths and spacing;
- truncation behavior;
- hidden/empty SSIDs;
- Unicode and invalid byte handling;
- negative RSSI values;
- channel rendering;
- security-tag order;
- final newline behavior.

### `system_airport.py`

Locates and runs the Apple reference command by absolute path. It is a test/research dependency, never a runtime dependency for ordinary scans.

### `probe.py`

Produces machine-readable diagnostic captures. Probe operations must be explicit and read-only. Do not automatically invoke arbitrary Objective-C selectors discovered through introspection. For undocumented properties, use an allowlist or user-supplied KVC keys and catch Objective-C exceptions.

### `cli.py`

Parses options and coordinates the other modules. Keep it thin. Exit statuses and stderr/stdout behavior are part of the compatibility surface and should receive tests.

## 5. Repository data classes

The repository distinguishes three kinds of evidence:

### Private reference material — never committed

Put supplied example code, copied Apple command output containing real networks, disassembly notes, and other private material under:

```text
reference/
captures/private/
```

Both locations are ignored by Git. `reference/README.md` is the only tracked file in `reference/`.

### Sanitized fixtures — committed

Put anonymized inputs and expected outputs under:

```text
tests/fixtures/
tests/golden/
captures/sanitized/
```

Before committing a scan, replace or deterministically hash:

- SSIDs;
- BSSIDs;
- interface identifiers where identifying;
- location-related metadata;
- timestamps when unnecessary.

Do not change raw flag integers, channel values, RSSI, PHY mode, or other fields relevant to decoding.

### Observation ledger — committed

Every undocumented field or mask hypothesis gets a document in `docs/observations/`. Use one observation file per concept or field. Include:

- observation ID;
- macOS version and build;
- hardware model/architecture;
- Python and PyObjC versions;
- CoreWLAN class and selector used;
- raw value in decimal and hexadecimal;
- Apple command output;
- controlled variable changed;
- interpretation;
- confidence;
- counterexamples;
- links to sanitized fixtures/tests.

A label becomes `confirmed` only after it has survived multiple controlled observations and no known counterexample. Prefer tests derived from observations over comments that merely state a conclusion.

## 6. Reverse-engineering workflow

Use differential experiments, changing one variable at a time when possible.

1. Capture environment metadata.
2. Run the Apple command and the Python scanner as close together as possible.
3. Store the complete raw CoreWLAN fields before interpretation.
4. Normalize nondeterministic ordering separately from formatting.
5. Correlate Apple tags with raw integer values.
6. Compute XOR between otherwise similar observations to identify candidate changed bits.
7. Test candidate masks against all prior captures, not just the newest pair.
8. Record unknown residual bits.
9. Add a focused fixture and unit test before changing a decoder table.
10. Re-run golden and differential tests on every available macOS generation.

Wi-Fi scans are time-sensitive. A comparison can be invalid when networks appear, disappear, roam, or change channel between the two commands. The comparison tool should distinguish:

- exact matched BSSID records;
- records present in only one scan;
- field mismatches on matched records;
- formatting-only differences;
- likely scan-timing differences.

Do not force equality by hiding unmatched records.

## 7. Flag decoder design

Use data-driven mask rules instead of nested conditionals. The generic decoder in `flags.py` supports rules shaped like:

```python
(mask, expected, label, priority, confidence, evidence_id)
```

Evaluation should be deterministic:

1. sort by priority and then declaration order;
2. include a label only when `(value & mask) == expected`;
3. track the union of masks used by matched rules;
4. calculate `unknown_bits = value & ~known_mask` within a declared field width;
5. preserve the original integer.

Some fields may be enums packed into bit ranges rather than independent booleans. Represent these with a multi-bit mask and exact expected value. Do not label each bit independently unless experiments demonstrate that interpretation.

Maintain separate decoder tables by field and, when evidence requires it, by macOS/CoreWLAN generation. Avoid one global table full of OS-version conditionals.

## 8. Testing strategy

### Unit tests

Run on any modern platform and cover pure Python behavior:

- bit-mask matching;
- unknown-bit retention;
- stable label order;
- model serialization;
- exact formatting;
- parsing of reference output;
- sanitization.

### Golden-output tests

Store sanitized normalized records plus exact expected text. Golden files are reviewed artifacts: do not regenerate them blindly during tests.

### Differential tests

Run only on macOS systems where the Apple command exists. Match rows by BSSID when possible. Capture both outputs even on failure.

### Legacy tests

On each old Mac:

```sh
python2.7 -m compileall -q src tests
PYTHONPATH=src python2.7 tests/legacy_runner.py
PYTHONPATH=src python2.7 -m airport_repl --help
```

Use `tools/run_legacy_over_ssh.sh` (set `PYTHON=` to pick the interpreter) from a development machine to copy a clean working tree and execute these checks remotely. Do not copy `reference/`, private captures, `.git/`, `.venv/`, or build artifacts.

### Modern development checks

```sh
uv sync --group dev
uv run python tools/check_py26_compat.py src/airport_repl
uv run pytest
uv run ruff check src tests tools
uv build --no-sources
./tools/run_py27_tests.sh
```

The compatibility checker is a guardrail, not proof of Python 2 compatibility.

## 9. LLM-driven development rules

These rules apply to Copilot and other coding agents:

1. Read `instructions.md`, `.github/copilot-instructions.md`, and the relevant observation documents before changing runtime behavior.
2. Never read all of `reference/` into context by default. Open only the specific example needed for the current task.
3. Never copy copyright headers, large code blocks, credentials, SSIDs, BSSIDs, or personal data from reference files into committed code or prompts.
4. Treat undocumented names and bit meanings as hypotheses until supported by fixtures.
5. Preserve raw values whenever adding an interpretation.
6. Add or update tests in the same change as behavior.
7. Do not modernize runtime syntax beyond the Python 2 source rules.
8. Do not add runtime dependencies without an explicit architecture decision.
9. Keep Objective-C bridging inside `corewlan.py` and `probe.py`.
10. Keep rendering deterministic and isolated in `formatter.py`.
11. Do not change golden output merely to make a failing test pass; explain the observed reference difference first.
12. Prefer small commits: acquisition, decoding, formatting, and packaging changes should be separable.

A useful task prompt for an agent is:

> Implement one narrowly scoped observation from `docs/observations/<id>.md`. Preserve the raw value, add a decoder rule with its confidence/evidence ID, add unit and golden tests, and keep all runtime code Python 2.7-compatible. Do not alter unrelated formatting.

## 10. Logging and privacy

Default CLI output should match the reference command and contain no debug information. Diagnostics go to stderr or a capture file only when explicitly requested.

Diagnostic captures should include a schema version. Use deterministic pseudonyms for SSIDs/BSSIDs during sanitization so the same network can be correlated across a capture without revealing its identity.

Never upload unsanitized Wi-Fi scans to GitHub issues, CI artifacts, or public LLM chats.

## 11. Versioning and releases

Use semantic versioning, but consider exact-output compatibility part of the public API.

Before publishing:

1. choose the final PyPI distribution name and check availability;
2. choose and add a licence;
3. replace placeholder repository URLs;
4. verify package metadata synchronization;
5. run modern tests and build with `uv build --no-sources`;
6. inspect the sdist and wheel contents;
7. install the wheel on a clean modern macOS environment;
8. install the wheel or sdist with the pinned legacy installer on at least one Python 2.7 Mac;
9. run differential tests on all available reference macOS versions;
10. publish to TestPyPI before PyPI;
11. tag the exact commit used for the release.

For Python 2 bootstrap environments, record the tested toolchain in `docs/compatibility.md`. Historical tooling will generally require an old pip and `setuptools<37`; do not let a legacy host upgrade packaging tools without explicit pins.

## 12. Initial milestones

### Milestone 0 — repository and compatibility

- Integrate the existing sample scan into `corewlan.py`.
- Confirm import and `--help` on Python 2.7.
- Capture one sanitized scan and reference output.
- Establish exact environment metadata.

### Milestone 1 — structural parity

- Match columns, spacing, ordering, and basic fields.
- Implement stable model/JSON capture schema.
- Add golden tests independent of CoreWLAN.

### Milestone 2 — security and capability tags

- Inventory every raw integer/bit field.
- Create observation documents and decoder tables.
- Retain unknown bits visibly in diagnostic mode.

### Milestone 3 — cross-version behavior

- Test multiple macOS/CoreWLAN generations.
- Introduce versioned decoder profiles only where evidence shows a difference.
- Document unavailable fields and permissions changes.

### Milestone 4 — public release

- Finalize naming, licence, documentation, CI, TestPyPI, and PyPI release.
- Publish a compatibility matrix based on tested systems, not assumptions.

## 13. Definition of done for each change

A change is complete when:

- runtime files remain Python 2.7-compatible and `tools/run_py27_tests.sh` passes;
- raw information is not lost;
- behavior is supported by an observation or public API documentation;
- unit/golden tests cover the behavior;
- output changes are intentional and reviewed;
- private reference material remains untracked;
- modern `uv` checks pass;
- relevant legacy hardware checks pass, or the untested gap is documented.
