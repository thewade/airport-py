# Copilot instructions

- Read `instructions.md` before changing code.
- Runtime code in `src/airport_repl/` must remain compatible with Python 2.6.
- Do not use annotations, f-strings, comprehensions unavailable in 2.6, `argparse`, `pathlib`, dataclasses, enums, or modern-only standard-library APIs.
- Keep CoreWLAN/PyObjC calls in `corewlan.py` or explicit read-only probes in `probe.py`.
- Preserve raw integer fields; decoded labels are additional data, never replacements.
- Undocumented meanings require an observation ID and confidence level.
- Never read or commit private files from `reference/` or `captures/private/` unless the user explicitly names a specific local file needed for the task.
- Add tests with every behavior change. Do not update golden files merely to silence failures.
- Keep acquisition, decoding, and formatting changes in separate commits when practical.
- Do not add runtime dependencies without explicit approval.
