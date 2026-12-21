#!/bin/sh
# Called asynchronously by the existing /usr/data/patch.sh boot hook.
# A single bounded attempt per boot, with stock UI fallback on failure.
set -eu
HERE=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
[ "$HERE" = /usr/data/GuppyScreen-CFS-C-FB1-Boot ] || exit 0
[ "$(id -u)" = 0 ] || exit 0
[ -f "$HERE/autostart.enabled" ] || exit 0
cd "$HERE"
set -- $(cat /proc/uptime)
BOOT_AGE=$(echo "$1" | cut -d. -f1)
# S51user also invokes patch.sh for stop/restart. Ignore late invocations.
[ "$BOOT_AGE" -lt 180 ] || exit 0
mkdir /tmp/guppy-cfsc-boot-once 2>/dev/null || exit 0
echo "Guppy boot attempt: $(date)"
READY=0
while [ -f "$HERE/autostart.enabled" ]; do
    set -- $(cat /proc/uptime)
    BOOT_AGE=$(echo "$1" | cut -d. -f1)
    if [ "$BOOT_AGE" -ge 600 ]; then
        echo "Timed out waiting for native services; stock display retained."
        exit 0
    fi
    RC=0
    python3 "$HERE/boot-ready.py" --early || RC=$?
    case "$RC" in
        0)
            READY=$((READY+1))
            # Give the newly launched native display several seconds to settle.
            [ "$READY" -ge 2 ] && break
            ;;
        2) exit 0;;
        *) READY=0;;
    esac
    sleep 3
done
[ -f "$HERE/autostart.enabled" ] || exit 0
# Reuse the proven manual start procedure, including its fresh preflight.
# No Klipper/Creality service modifications, no automatic restart loop.
if sh "$HERE/start-fb1-trial.sh" --early-boot; then
    echo "Guppy boot start succeeded."
else
    echo "Guppy boot start failed; stock display retained or restored by trial wrapper."
fi
