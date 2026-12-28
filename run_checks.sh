#!/usr/bin/env bash
# Run the CoW fill check for every order UID in a file and keep a log.
# Usage: ./run_checks.sh [uid_file]
# Exit codes: 0 match, 1 could not check, 2 needs review
set -euo pipefail

cd "$(dirname "$0")"                      # cron starts in another folder
uid_file="${1:-uids.txt}"
checker="${CHECKER:-python3 onchain.py}"  # tests replace this with a fake
log_dir="${LOG_DIR:-logs}"

if [[ ! -s "$uid_file" ]]; then
    echo "UID file is missing or empty: $uid_file" >&2
    exit 1
fi
mkdir -p "$log_dir"

# mkdir either succeeds or fails in one step, so it works as a lock.
if ! mkdir "$log_dir/lock" 2>/dev/null; then
    echo "Another run is in progress (or remove $log_dir/lock)" >&2
    exit 1
fi
trap 'rmdir "$log_dir/lock"' EXIT

log="$log_dir/$(date -u +%Y-%m-%d).log"
uids=$(grep -v -e '^#' -e '^[[:space:]]*$' "$uid_file" || true)
if [[ -z "$uids" ]]; then
    echo "No UIDs in $uid_file" >&2
    exit 1
fi

echo "=== $(date -u +%FT%TZ) start ===" >> "$log"
status=0
# Word splitting is intended: each UID and command word is one argument.
$checker $uids >> "$log" 2>&1 || status=$?
echo "=== $(date -u +%FT%TZ) exit $status ===" >> "$log"

# Delete logs older than 14 days.
find "$log_dir" -name '*.log' -mtime +14 -delete

if [[ $status -ne 0 ]]; then
    echo "Check finished with code $status, see $log" >&2
fi
exit "$status"
