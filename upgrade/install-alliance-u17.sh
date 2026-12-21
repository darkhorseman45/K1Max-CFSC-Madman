#!/bin/sh
# U14, U15 or U16 -> U17, GUI and Update Center only. BusyBox compatible.
set -eu
P=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
B=/usr/data/GuppyScreen-CFS-C-FB1-Boot
H="$B/update-center-tool"
D="$B/alliance-barracuda-u17-backup"
OLD14=9fc35ce8f974d48d8d9594bdfa78a213bbbda5af31ef026c3edd332f3c1baf66
OW14=d73d3e425598c586bb5ced3a79c7d7e75582bc43a2e0ec7eef7a4febcb5720a4
OLD15=16ea397641770f927db4ffc0b9c89d565442ec16c0228a38f7ecae48f1c24303
OW15=17af474bd519b54ef6fa88938d0688380dae3e6dfdbb25f3fb9e1bf55fc97e1a
OLD16=35b02c7200906d4c279eb97d1449069f5b66dea3959ebdb64e1c4333247fe43f
OW16=7278cca67d3b342d63368ae33dd1e23faa247cf8af8a3271a502f26281b2c160
NEW=1150a468bc831859da951f09b7a52eda97ecb682ab3dde93d2ad896ba74b217f
NW=3904b6cf4526d8a50442aff6b4196dabb866b7199760cc4741a8e397f5c3d9a0
MODE=${1:-install}
fail(){ echo "STOP: $*" >&2;exit 1; }
hash(){ sha256sum "$1" | awk '{print $1}'; }
regular(){ [ -f "$1" ] && [ ! -L "$1" ]; }
same(){ regular "$1" && [ "$(hash "$1")" = "$2" ]; }
pair(){ same "$1/guppyscreen" "$2" && regular "$1/binary.sha256" && [ "$(cat "$1/binary.sha256")" = "$2  guppyscreen" ]; }
files(){ pair "$B" "$1" && same "$H/update-center.py" "$2"; }
backup_pair(){ [ -d "$D" ] && [ ! -L "$D" ] && pair "$D" "$1" && same "$D/update-center.py" "$2"; }
backup_ok(){ backup_pair "$OLD14" "$OW14" || backup_pair "$OLD15" "$OW15" || backup_pair "$OLD16" "$OW16"; }
select_active(){
 if files "$OLD14" "$OW14";then OLD="$OLD14";OW="$OW14";BASE="U14"
 elif files "$OLD15" "$OW15";then OLD="$OLD15";OW="$OW15";BASE="U15"
 elif files "$OLD16" "$OW16";then OLD="$OLD16";OW="$OW16";BASE="U16"
 else return 1;fi
}
select_backup(){
 if backup_pair "$OLD14" "$OW14";then OLD="$OLD14";OW="$OW14";BASE="U14"
 elif backup_pair "$OLD15" "$OW15";then OLD="$OLD15";OW="$OW15";BASE="U15"
 elif backup_pair "$OLD16" "$OW16";then OLD="$OLD16";OW="$OW16";BASE="U16"
 else return 1;fi
}
running(){ pidof guppyscreen >/dev/null 2>&1; }
check_idle(){
 python3 -B "$P/check-idle.py" &&
 python3 -B "$B/preflight.py" &&
 python3 -B - <<'PY'
import json
from urllib.request import urlopen
with urlopen('http://127.0.0.1:7125/printer/objects/query?cfs_tip_lab',timeout=5) as r:
 lab=json.load(r)['result']['status']['cfs_tip_lab']
if lab.get('lab_version')!=3 or lab.get('running') is not False or lab.get('dirty') is not False or lab.get('external_change') is not False:
 raise SystemExit('STOP: U14 Tip Lab v3 must be idle without unsaved or external changes.')
print('PASS: U14 Tip Lab ready; no unsaved profiles.')
PY
}
worker_idle(){
 python3 -B -c 'import os,fcntl; p="/tmp/guppy-update-center/worker.lock"
if os.path.exists(p):
 f=open(p,"a");fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)'
}
stop_gui(){
 if running;then sh "$B/stop-fb1-trial.sh" || return 1;fi
 i=0;while running;do i=$((i+1));[ "$i" -le 15 ]||return 1;sleep 1;done
}
start_gui(){
 if ! running;then sh "$B/start-fb1-trial.sh" || return 1;fi
 sleep 3
 running
}
[ "$(id -u)" = 0 ] || fail "Run as root."
for d in "$B" "$H";do [ -d "$d" ] && [ ! -L "$d" ] || fail "Missing expected directory: $d";done
regular "$B/start-fb1-trial.sh" && regular "$B/stop-fb1-trial.sh" && regular "$B/preflight.py" || fail "Missing display wrapper."
(cd "$P" && sha256sum -c payload.sha256) || fail "Package checksum failed."
pair "$P" "$NEW" && same "$P/update-center.py" "$NW" || fail "Package mismatch."
case "$MODE" in
status)
 sha256sum "$B/guppyscreen" "$H/update-center.py"
 pidof guppyscreen || true
 if files "$NEW" "$NW";then echo "U17 files installed."
 elif select_active;then echo "$BASE files installed."
 else echo "Unrecognized or mixed files. No change made.";fi
 if select_backup;then echo "Verified $BASE backup: $D";fi
 exit 0;;
check)
 select_active || fail "Exact U14, U15 or U16 display and matching Update Center needed. Install U14 first if older."
 check_idle;worker_idle || fail "Update Center busy.";exit 0;;
install)
 if files "$NEW" "$NW";then echo "U17 already installed. Use finish if the display is not running.";exit 0;fi
 select_active || fail "Exact U14, U15 or U16 display and matching Update Center needed. Install U14 first if older."
 SRC="$P";FROM="$OLD";FW="$OW";TO="$NEW";TW="$NW";;
restore)
 select_backup || fail "No valid U14, U15 or U16 backup."
 files "$NEW" "$NW" || fail "Expected exact U17 files before restoring."
 SRC="$D";FROM="$NEW";FW="$NW";TO="$OLD";TW="$OW";;
finish)
 files "$NEW" "$NW" || fail "Expected installed U17."
 check_idle;start_gui || fail "Start failed. Inspect trial-console.log.";exit 0;;
*) fail "Use check/install/status/finish/restore.";;
esac
LOCK=/tmp/alliance-u17-install.lock
mkdir "$LOCK" || fail "Another installation is active (or lock remained after interruption)."
T=
cleanup(){ [ -z "$T" ] || rm -rf "$T"; rm -f "$H/.u17-worker.$$"; rmdir "$LOCK" 2>/dev/null || true; }
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
check_idle || fail "Wait for printer and CFS-C to be idle; no files changed."
worker_idle || fail "Update Center busy."
if [ "$MODE" = install ];then
 if [ ! -e "$D" ];then
  mkdir -m 700 "$D"
  cp -p "$B/guppyscreen" "$B/binary.sha256" "$H/update-center.py" "$D/"
  sync
 fi
 backup_pair "$FROM" "$FW" || fail "Backup is invalid or belongs to a different baseline."
fi
T=$(mktemp -d "$B/.u17-stage.XXXXXX")
stage(){
 # Preserve target permissions/owner; stream copies without Python buffering.
 cp -p "$B/guppyscreen" "$T/guppyscreen"
 cp -p "$B/binary.sha256" "$T/binary.sha256"
 cp -p "$H/update-center.py" "$H/.u17-worker.$$"
 cat "$1/guppyscreen" > "$T/guppyscreen"
 cat "$1/binary.sha256" > "$T/binary.sha256"
 cat "$1/update-center.py" > "$H/.u17-worker.$$"
 pair "$T" "$2" && same "$H/.u17-worker.$$" "$3"
}
activate(){
 ! running || return 1
 mv -f "$T/guppyscreen" "$B/guppyscreen" &&
 mv -f "$T/binary.sha256" "$B/binary.sha256" &&
 mv -f "$H/.u17-worker.$$" "$H/update-center.py" && sync
}
stage "$SRC" "$TO" "$TW" || fail "Staging failed; active files unchanged."
stop_gui || fail "Could not stop Guppy; active files unchanged."
check_idle || fail "Printer state changed; active files unchanged. Start original Guppy when idle."
worker_idle || fail "Update Center busy."
files "$FROM" "$FW" || fail "Original files changed."
activate || fail "Activation incomplete; backup at $D. Do not reboot or retry blindly."
files "$TO" "$TW" || fail "Activation checksum mismatch; backup at $D."
if start_gui;then
 echo "PASS: Alliance Electronics U17 installed; Guppy running. No Klipper restart or config change."
 exit 0
fi
echo "Display launch failed; checking whether the verified previous build can be restored."
if [ "$MODE" = install ] && check_idle && stop_gui && worker_idle && backup_pair "$FROM" "$FW";then
 if stage "$D" "$OLD" "$OW" && activate && files "$OLD" "$OW" && start_gui;then
  echo "Previous $BASE display restored."
 else
  echo "Recovery not completed. Verified backup remains at $D."
 fi
fi
exit 1
