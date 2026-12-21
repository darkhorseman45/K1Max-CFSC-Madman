#!/bin/sh
# Persistent service separate from the display, with bounded crash recovery.
set -eu
B=/usr/data/GuppyScreen-CFS-C-FB1-Boot
RUN=/tmp/guppy-ip-config
[ "$(id -u)" = 0 ] || exit 1
[ -f "$B/wifi-network.enabled" ] && [ ! -f "$B/wifi-network.disabled" ] || exit 0
umask 077
if [ ! -d "$RUN" ]; then mkdir -m 700 "$RUN" 2>/dev/null || true; fi
[ ! -L "$RUN" ] && [ -d "$RUN" ] || exit 1
case "${1:-start}" in
start)
    nohup /bin/sh "$B/wifi-network-start.sh" supervise </dev/null >/dev/null 2>&1 &
    ;;
supervise)
    # One per boot; recover stale lock if the shell has exited. The Python
    # process also uses an independent exclusive flock.
    if ! mkdir "$RUN/supervisor.lock" 2>/dev/null; then
        OLD=$(cat "$RUN/supervisor.lock/pid" 2>/dev/null || true)
        case "$OLD" in ''|*[!0-9]*) exit 0;; esac
        if kill -0 "$OLD" 2>/dev/null; then exit 0; fi
        rm -f "$RUN/supervisor.lock/pid"
        rmdir "$RUN/supervisor.lock" 2>/dev/null || exit 0
        mkdir "$RUN/supervisor.lock" 2>/dev/null || exit 0
    fi
    echo $$ > "$RUN/supervisor.lock/pid"
    trap 'rm -f "$RUN/supervisor.lock/pid"; rmdir "$RUN/supervisor.lock" 2>/dev/null || true' EXIT
    i=0
    while [ -f "$B/wifi-network.enabled" ] && [ ! -f "$B/wifi-network.disabled" ]; do
        # Bounded log for each restart, not a continuously growing persistent log.
        python3 -B -u "$B/wifi_static.py" > "$RUN/service.log" 2>&1 && break
        i=$((i+1))
        [ "$i" -lt 4 ] || break
        sleep 3
    done
    ;;
*) exit 1;;
esac
