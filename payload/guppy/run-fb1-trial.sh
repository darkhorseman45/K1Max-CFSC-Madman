#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
cd "$HERE"
VPID="$1"
EARLY="${2:-0}"
GUPPY_PID=
MIRROR_PID=
restore() {
    if [ -n "$MIRROR_PID" ] && [ -r "/proc/$MIRROR_PID/cmdline" ] &&
       tr '\000' '\n' < "/proc/$MIRROR_PID/cmdline" | grep -Fxq "$HERE/guppy_mirror.py"; then
        kill -TERM "$MIRROR_PID" 2>/dev/null || true
    fi
    if [ -n "$GUPPY_PID" ] && [ "$(readlink "/proc/$GUPPY_PID/exe" 2>/dev/null || true)" = "$HERE/guppyscreen" ]; then
        kill -TERM "$GUPPY_PID" 2>/dev/null || true
        wait "$GUPPY_PID" 2>/dev/null || true
    fi
    if [ "$(cat "/proc/$VPID/comm" 2>/dev/null || true)" = vectorp ]; then
        kill -CONT "$VPID" 2>/dev/null || true
        echo "Stock vectorp resumed."
    fi
    rm -f "$HERE/guppy.pid" "$HERE/vectorp.pid" "$HERE/wrapper.pid"
}
trap restore 0
trap 'exit 1' INT TERM
[ "$(cat "/proc/$VPID/comm")" = vectorp ]
echo "$VPID" > "$HERE/vectorp.pid"
kill -STOP "$VPID"
grep -q '^State:.*T' "/proc/$VPID/status" || { sleep 1; grep -q '^State:.*T' "/proc/$VPID/status"; }
REMOTE=0
[ ! -f "$HERE/remote.enabled" ] || REMOTE=1
GUPPY_BOOT_WAIT_CFS="$EARLY" GUPPY_REMOTE_TOUCH="$REMOTE" GUPPY_FRAMEBUFFER=/dev/fb1 "$HERE/guppyscreen" &
GUPPY_PID=$!
echo "$GUPPY_PID" > "$HERE/guppy.pid"
if [ "$REMOTE" = 1 ]; then
    python3 "$HERE/guppy_mirror.py" >> "$HERE/mirror-console.log" 2>&1 </dev/null &
    MIRROR_PID=$!
fi
wait "$GUPPY_PID"
