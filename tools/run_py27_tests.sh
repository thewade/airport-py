#!/bin/sh
# Run the unit tests and CLI smoke checks on Python 2.7.
#
# uv cannot install or manage Python 2, so the interpreter comes from:
#   1. $PY27 if set;
#   2. pyenv's 2.7.18 (`pyenv install 2.7.18`);
#   3. python2.7 on PATH.
set -eu

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"

if [ -z "${PY27:-}" ]; then
    if command -v pyenv >/dev/null 2>&1 && pyenv prefix 2.7.18 >/dev/null 2>&1; then
        PY27="$(pyenv prefix 2.7.18)/bin/python"
    elif command -v python2.7 >/dev/null 2>&1; then
        PY27="$(command -v python2.7)"
    else
        echo "Python 2.7 not found; run 'pyenv install 2.7.18' or set PY27" >&2
        exit 2
    fi
fi

export PYTHONPATH=src
export PYTHONDONTWRITEBYTECODE=1

"$PY27" --version
"$PY27" -c "import compileall, sys; sys.exit(not compileall.compile_dir('src', quiet=1) or not compileall.compile_dir('tests', quiet=1))"
find src tests -name '*.pyc' -delete
"$PY27" tests/legacy_runner.py
"$PY27" -m airport_repl --help >/dev/null
"$PY27" -m airport_repl --replay tests/fixtures/captures/synthetic_replay.json >/dev/null
"$PY27" -m airport_repl --replay tests/fixtures/captures/synthetic_replay.json --json >/dev/null
echo "Python 2.7 checks passed."
