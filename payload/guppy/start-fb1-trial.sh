#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
cd "$HERE"
EARLY=0
case "${1-}" in
    '') ;;
    --early-boot)
        [ -f "$HERE/autostart.enabled" ] || { echo "Autostart is not enabled."; exit 1; }
        EARLY=1 ;;
    *) echo "Unknown startup argument."; exit 1;;
esac
[ "$(id -u)" = 0 ] || { echo "SSH as root."; exit 1; }
[ -c /dev/fb1 ] && [ -c /dev/input/event0 ] || { echo "Missing display or touch device."; exit 1; }
[ "$(cat /sys/class/graphics/fb1/virtual_size)" = "800,480" ] && [ "$(cat /sys/class/graphics/fb1/bits_per_pixel)" = "32" ] || { echo "Unexpected fb1 mode. No changes."; exit 1; }
(cd "$HERE" && sha256sum -c binary.sha256)
if [ "$EARLY" = 1 ]; then
    python3 "$HERE/boot-ready.py" --early
else
    python3 "$HERE/preflight.py"
fi
chmod 755 "$HERE/guppyscreen"
mkdir -p /usr/data/printer_data/logs /usr/data/printer_data/thumbnails
set -- $(for p in /proc/[0-9]*; do
    [ "$(cat "$p/comm" 2>/dev/null)" = vectorp ] || continue
    ls -l "$p/fd" 2>/dev/null | grep -q '/dev/fb1$' || continue
    basename "$p"
done)
[ "$#" = 1 ] || { echo "Expected one vectorp process owning fb1. No changes."; exit 1; }
VPID="$1"
[ "$(cat "/proc/$VPID/comm")" = vectorp ] || { echo "Unexpected stock display process."; exit 1; }
ls -l "/proc/$VPID/fd" 2>/dev/null | grep -q '/dev/fb1$' || { echo "vectorp does not own fb1. No changes."; exit 1; }
if grep -q '^State:.*T' "/proc/$VPID/status"; then echo "vectorp already suspended. Restore the earlier trial first."; exit 1; fi
# First stop only the previous custom fb0 trial, not system services.
for p in $(pidof guppyscreen || true); do
    exe=$(readlink "/proc/$p/exe" || true)
    case "$exe" in
       /usr/data/GuppyScreen-CFS-C/guppyscreen) kill -TERM "$p" ;;
       *) echo "Another Guppy process exists: $exe. Stop it via its own procedure."; exit 1 ;;
    esac
done
sleep 1
if pidof guppyscreen >/dev/null 2>&1; then echo "Previous Guppy still running; refusing trial."; exit 1; fi
nohup sh "$HERE/run-fb1-trial.sh" "$VPID" "$EARLY" > "$HERE/trial-console.log" 2>&1 </dev/null &
WRAPPER=$!
echo "$WRAPPER" > "$HERE/wrapper.pid"
sleep 4
if ! kill -0 "$WRAPPER" 2>/dev/null || ! [ -s "$HERE/guppy.pid" ]; then
    echo "Trial failed. Stock vectorp should have been resumed. Log:"
    cat "$HERE/trial-console.log"
    exit 1
fi
PID=$(cat "$HERE/guppy.pid")
if ! kill -0 "$PID" 2>/dev/null || [ "$(readlink "/proc/$PID/exe" || true)" != "$HERE/guppyscreen" ]; then
    echo "Guppy exited; restoring vectorp."
    kill -TERM "$WRAPPER" 2>/dev/null || true
    cat "$HERE/trial-console.log"
    exit 1
fi
echo "FB1 trial running. Display process vectorp suspended; nexusp and solusp untouched."
echo "Stop when idle with: sh $HERE/stop-fb1-trial.sh"
tail -n 12 "$HERE/trial-console.log"
