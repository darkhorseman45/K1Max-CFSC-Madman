#!/bin/sh
set -eu
B=/usr/data/K1Max-CFSC-Release
F=/usr/data/fluidd
G=/usr/data/GuppyScreen-CFS-C-FB1-Boot
if [ -f "$G/wifi-network.enabled" ];then
    # Do not strand SSH on an unconfirmed static address when disabling.
    python3 -B "$G/wifi_static.py" restore-check
fi
python3 "$B/control.py" stop
if [ -f "$G/wifi-network.enabled" ];then
    touch "$G/wifi-network.disabled"
    rm -f "$G/wifi-network.enabled"
fi
if [ -s "$B/nginx.pid" ]; then
    nginx -s quit -c "$F/nginx/nginx.conf" || true
fi
if [ -s "$B/bridge.pid" ]; then
    PID=$(cat "$B/bridge.pid")
    case "$PID" in ''|*[!0-9]*) exit 1;; esac
    if tr '\000' '\n' < "/proc/$PID/cmdline" 2>/dev/null | grep -Fxq "$F/webcam_bridge.py"; then
        kill -TERM "$PID" || true
    fi
fi
echo 'No local settings or calibration results deleted. Optional macro pack requires its own rollback.'
