#!/bin/sh
set -eu
B=/usr/data/K1Max-CFSC-Release
G=/usr/data/GuppyScreen-CFS-C-FB1-Boot
[ "$(id -u)" = 0 ] && [ -f "$B/enabled" ]
sh "$B/memory-tune.sh" apply || echo "Memory tune unavailable; native defaults retained" >&2
mkdir /tmp/kmax-cfsc-start.lock || { echo 'Startup already in progress.'; exit 1; }
trap 'rmdir /tmp/kmax-cfsc-start.lock' 0
python3 "$B/control.py" passive
sh "$B/start-web.sh"
if [ -s "$G/guppy.pid" ] && [ "$(readlink "/proc/$(cat "$G/guppy.pid")/exe" 2>/dev/null || true)" = "$G/guppyscreen" ]; then
    echo 'Guppy is already running.'
else
    sh "$G/start-fb1-trial.sh"
fi
