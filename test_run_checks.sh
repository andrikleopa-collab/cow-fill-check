#!/usr/bin/env bash
# Offline tests for run_checks.sh, using fake checkers.
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
echo "0xabc" > "$tmp/uids"
: > "$tmp/empty"

expect() {  # expect <code> <checker> <uid_file>
    local got=0
    CHECKER="$2" LOG_DIR="$tmp/logs" ./run_checks.sh "$3" >/dev/null 2>&1 || got=$?
    if [[ $got -ne $1 ]]; then
        echo "FAIL: wanted $1, got $got ($2 $3)"
        exit 1
    fi
    echo "ok: exit $1 ($2)"
}

expect 0 true "$tmp/uids"
expect 1 false "$tmp/uids"
printf '#!/bin/sh\nexit 2\n' > "$tmp/review"
chmod +x "$tmp/review"
expect 2 "$tmp/review" "$tmp/uids"
expect 1 true "$tmp/empty"
