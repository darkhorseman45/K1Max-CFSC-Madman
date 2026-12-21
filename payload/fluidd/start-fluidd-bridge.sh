#!/bin/sh
# Standalone user-data startup. Does not start or restart nginx or Klipper.
BASE=/usr/data/fluidd
PY=/usr/bin/python3

port_open() {
    "$PY" - "$1" <<'PY' >/dev/null 2>&1
import socket, sys
with socket.create_connection(('127.0.0.1', int(sys.argv[1])), 1):
    pass
PY
}

# Do not start a second instance if the port is already in use.
start_one() {
    port="$1"
    script="$2"
    log="$3"
    if port_open "$port"; then
        echo "Port $port already listening; left alone."
        return 0
    fi
    if [ ! -r "$BASE/$script" ]; then
        echo "Missing $BASE/$script" >&2
        return 1
    fi
    nohup "$PY" -u "$BASE/$script" </dev/null >>"$BASE/$log" 2>&1 &
    echo "$!" >"$BASE/$script.pid"
    i=0
    while [ "$i" -lt 5 ]; do
        sleep 1
        if port_open "$port"; then
            echo "$script is listening on $port."
            return 0
        fi
        i=$((i+1))
    done
    echo "$script did not listen on $port. Check $BASE/$log." >&2
    return 1
}

case "${1:-start}" in
start)
    if [ ! -x "$PY" ]; then echo "Missing $PY" >&2; exit 1; fi
    result=0
    start_one 7126 webcam_bridge.py webcam-bridge.log || result=1
    if port_open 8080; then
        echo "Camera port 8080 already listening; left alone."
    elif command -v ffmpeg >/dev/null 2>&1 && [ -e /dev/video0 ]; then
        start_one 8080 camera-server-v2.py camera-server.log || result=1
    else
        echo "Camera not started: ffmpeg or /dev/video0 is missing."
    fi
    exit "$result"
    ;;
status)
    for port in 4408 7125 7126 8080 4491; do
        if port_open "$port"; then echo "$port: listening"; else echo "$port: not listening"; fi
    done
    "$PY" "$BASE/webcam_bridge.py" --check
    ;;
*)
    echo "Usage: sh $0 start|status" >&2
    exit 2
    ;;
esac
