#!/bin/sh
# This file is invoked synchronously before native Klipper startup by S51user.
set -eu
B=/usr/data/K1Max-CFSC-Release
[ -f "$B/enabled" ] || exit 0
[ -f /usr/data/GuppyScreen-CFS-C-FB1-Boot/autostart.enabled ] || exit 0
sh "$B/memory-tune.sh" apply || echo "Memory tune unavailable; native defaults retained" >&2
mkdir /tmp/kmax-cfsc-boot.lock 2>/dev/null || exit 0
if ! python3 "$B/control.py" bind >>"$B/boot.log" 2>&1; then
    echo 'Native controller check failed; leaving Creality stock.' >>"$B/boot.log"
    exit 0
fi
nohup sh "$B/boot-background.sh" </dev/null >>"$B/boot.log" 2>&1 &
