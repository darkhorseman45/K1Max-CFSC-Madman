#!/bin/sh
set -eu
B=/usr/data/K1Max-CFSC-Release
F=/usr/data/fluidd
[ -f "$B/enabled" ]
port_open() {
    /usr/bin/python3 - "$1" <<'PY' >/dev/null 2>&1
import socket,sys
with socket.create_connection(('127.0.0.1',int(sys.argv[1])),1): pass
PY
}
if ! port_open 7126; then
    nohup /usr/bin/python3 -u "$F/webcam_bridge.py" </dev/null >>"$B/webcam-bridge.log" 2>&1 &
    echo "$!" > "$B/bridge.pid"
fi
# Do not take the native camera device away from Creality.
if ! port_open 8080; then
    echo 'Native camera port 8080 not ready; review camera instructions in manual.'
fi
if port_open 4408; then
    if [ ! -s "$B/nginx.pid" ] || ! kill -0 "$(cat "$B/nginx.pid")" 2>/dev/null; then
        echo 'Another service owns port 4408; left unchanged.' >&2; exit 1
    fi
else
    nginx -t -c "$F/nginx/nginx.conf"
    nginx -c "$F/nginx/nginx.conf"
fi
G=/usr/data/GuppyScreen-CFS-C-FB1-Boot
if [ -f "$G/wifi-network.enabled" ]; then
    /bin/sh "$G/wifi-network-start.sh" start
fi
echo 'Fluidd: http://PRINTER-IP:4408'
