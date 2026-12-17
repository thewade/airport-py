#!/bin/sh
# Collect an evidence bundle on a remote Mac and copy it back.
#
# Builds the zipapp locally, copies it to a temporary directory on HOST, runs
# `airport-scan --collect-evidence` there with any extra options, copies the
# bundle into captures/private/evidence/ and removes the remote directory.
# Exits with the remote collector's status (0 complete, 3 partial bundle).
#
#   [PYTHON=python2.7] tools/collect_evidence_over_ssh.sh user@old-mac \
#       [--sanitize] [--note "WPA3 enabled on test AP"] [--interface en1]
set -eu

if [ "$#" -lt 1 ]; then
    echo "usage: [PYTHON=python2.7] $0 user@host [airport-scan options...]" >&2
    exit 2
fi

HOST=$1
shift
PYTHON=${PYTHON:-python2.7}
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$REPO_ROOT/captures/private/evidence"
PYZ="$REPO_ROOT/dist/airport-scan.pyz"

quote() {
    printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"
}

ARGS=""
for arg in "$@"; do
    ARGS="$ARGS $(quote "$arg")"
done

python3 "$REPO_ROOT/tools/build_pyz.py" "$PYZ"

REMOTE_DIR=$(ssh "$HOST" 'mktemp -d /tmp/airport-evidence.XXXXXX')
scp -q "$PYZ" "$HOST:$REMOTE_DIR/airport-scan.pyz"

set +e
ssh "$HOST" "cd '$REMOTE_DIR' && $PYTHON airport-scan.pyz --collect-evidence bundles$ARGS"
status=$?
set -e

mkdir -p "$DEST"
if scp -q -r "$HOST:$REMOTE_DIR/bundles/*" "$DEST/"; then
    echo "copied bundle to $DEST" >&2
else
    echo "no bundle was copied back" >&2
fi
ssh "$HOST" "rm -rf '$REMOTE_DIR'"
exit "$status"
