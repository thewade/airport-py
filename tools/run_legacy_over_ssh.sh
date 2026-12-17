#!/bin/sh
# Copy a clean tree to a legacy Mac and run the Python 2 checks there.
# Set PYTHON to choose the remote interpreter (default: python2.7).
set -eu

if [ "$#" -lt 1 ]; then
    echo "usage: [PYTHON=python2.7] $0 user@legacy-mac [remote-directory]" >&2
    exit 2
fi

HOST=$1
REMOTE_DIR=${2:-/tmp/airport-cli-replica-test}
PYTHON=${PYTHON:-python2.7}

rsync -az --delete \
    --exclude .git/ \
    --exclude .venv/ \
    --exclude reference/ \
    --exclude captures/private/ \
    --exclude captures/local/ \
    --exclude build/ \
    --exclude dist/ \
    ./ "$HOST:$REMOTE_DIR/"

ssh "$HOST" "cd '$REMOTE_DIR' && \
    $PYTHON -m compileall -q src tests && \
    PYTHONPATH=src $PYTHON tests/legacy_runner.py && \
    PYTHONPATH=src $PYTHON -m airport_repl --help"
