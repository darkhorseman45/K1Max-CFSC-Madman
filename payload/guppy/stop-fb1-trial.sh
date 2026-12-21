#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || exit 1
python3 "$HERE/preflight.py"
if [ -f "$HERE/guppy.pid" ]; then
    PID=$(cat "$HERE/guppy.pid")
    case "$PID" in ''|*[!0-9]*) echo "Invalid PID"; exit 1;; esac
    if [ "$(readlink "/proc/$PID/exe" 2>/dev/null || true)" = "$HERE/guppyscreen" ]; then
        kill -TERM "$PID"
    fi
fi
sleep 2
# Fallback if the wrapper was terminated unexpectedly.
if [ -f "$HERE/vectorp.pid" ]; then
    VPID=$(cat "$HERE/vectorp.pid")
    case "$VPID" in ''|*[!0-9]*) echo "Invalid stock PID"; exit 1;; esac
    if [ "$(cat "/proc/$VPID/comm" 2>/dev/null || true)" = vectorp ]; then
        kill -CONT "$VPID"
    fi
fi
echo "Trial stopped; stock display resumed. If image remains stale, reboot while idle."
