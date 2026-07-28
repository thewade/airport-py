#!/bin/sh
set -eu

if [ "$#" -lt 1 ]; then
    echo "usage: $0 user@legacy-mac [remote-directory]" >&2
    exit 2
fi

HOST=$1
REMOTE_DIR=${2:-/tmp/airport-cli-replica-test}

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
    python2.6 -m compileall -q src tests && \
    PYTHONPATH=src python2.6 tests/legacy_runner.py && \
    PYTHONPATH=src python2.6 -m airport_repl --help"
