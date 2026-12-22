#!/bin/sh
# U17 display-only preview patch. Does not restart Klipper or modify CFS-C.
set -eu
P=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
B=/usr/data/GuppyScreen-CFS-C-FB1-Boot
D="$B/print-preview-u17-backup"
S=1150a468bc831859da951f09b7a52eda97ecb682ab3dde93d2ad896ba74b217f
E=b369ed45d3348473edb8bb45f0483dbc49b20a2ee3f4b08e588c070191c9487e
NS=16eacbb4e7a8176694c4d6388e439ec22891fb1d41ba5fa259bf286887d1f83d
NE=51ca30604cd477d25a3504ca440c06826b58b4f6fccdd90c89a6241c4f98a6c1
fail(){ echo "STOP: $*" >&2; exit 1; }
hash(){ sha256sum "$1" | awk '{print $1}'; }
running(){ pidof guppyscreen >/dev/null 2>&1; }
pair(){ [ -f "$1/guppyscreen" ] && [ -f "$1/binary.sha256" ] && [ "$(hash "$1/guppyscreen")" = "$2" ] && [ "$(cat "$1/binary.sha256")" = "$2  guppyscreen" ]; }
[ -d "$B" ] || fail "Guppy directory missing."
CUR=$(hash "$B/guppyscreen")
ACTION=${1:-install}
case "$CUR" in
 "$S") BASE="$S"; NEW="$NS"; VARIANT=standard; INSTALLED=no;;
 "$E") BASE="$E"; NEW="$NE"; VARIANT=english; INSTALLED=no;;
 "$NS") BASE="$S"; NEW="$NS"; VARIANT=standard; INSTALLED=yes;;
 "$NE") BASE="$E"; NEW="$NE"; VARIANT=english; INSTALLED=yes;;
 *) fail "Unrecognized Guppy build: $CUR. No files changed.";;
esac
if [ "$ACTION" = status ]; then
 echo "U17 $VARIANT; Print Preview update installed: $INSTALLED"
 echo "Guppy SHA256: $CUR"
 running && echo "Guppy running." || echo "Guppy not running."
 exit 0
fi
[ "$(id -u)" = 0 ] || fail "Run as root."
(cd "$P" && sha256sum -c SHA256SUMS) || fail "Invalid package."
pair "$B" "$CUR" || fail "Installed checksum record does not match."
case "$ACTION" in
 install)
  [ "$INSTALLED" = no ] || { echo "Already installed."; exit 0; }
  SOURCE="$P/guppyscreen-$VARIANT"; TARGET="$NEW";;
 restore)
  [ "$INSTALLED" = yes ] || fail "Already on original U17."
  pair "$D" "$BASE" || fail "Original binary backup missing or invalid."
  SOURCE="$D/guppyscreen"; TARGET="$BASE";;
 *) fail "Use install, status, or restore.";;
esac
[ "$(hash "$SOURCE")" = "$TARGET" ] || fail "Unexpected payload."
python3 -B "$B/preflight.py"
# Preserve the exact installed binary, including the English add-on if present.
if [ "$ACTION" = install ]; then
 if [ -e "$D" ]; then pair "$D" "$BASE" || fail "Existing backup does not match current build."
 else mkdir "$D"; cp -p "$B/guppyscreen" "$B/binary.sha256" "$D/"; fi
fi
T="$B/.preview-stage-$$"
mkdir "$T"
trap 'rm -rf "$T"' EXIT
cp -p "$B/guppyscreen" "$B/binary.sha256" "$T/"
cp -p "$SOURCE" "$T/new"
chmod 755 "$T/new"
printf '%s  guppyscreen\n' "$TARGET" > "$T/new.sha"
WAS_RUNNING=no
if running; then
 WAS_RUNNING=yes
 sh "$B/stop-fb1-trial.sh"
 i=0
 while running; do i=$((i+1)); [ "$i" -lt 15 ] || fail "Guppy did not stop."; sleep 1; done
fi
if mv "$T/new" "$B/guppyscreen" && mv "$T/new.sha" "$B/binary.sha256" && pair "$B" "$TARGET"; then
 if [ "$WAS_RUNNING" = no ] || { sh "$B/start-fb1-trial.sh" && sleep 3 && running; }; then
  echo "PASS: Print Preview $ACTION complete ($VARIANT). No Klipper restart or config change."
  exit 0
 fi
fi
echo "Display replacement failed; restoring previous files." >&2
if running; then sh "$B/stop-fb1-trial.sh" || fail "Could not stop display; backup: $D"; fi
cp -p "$T/guppyscreen" "$T/binary.sha256" "$B/"
if [ "$WAS_RUNNING" = yes ]; then sh "$B/start-fb1-trial.sh" || true; fi
fail "Previous U17 files restored."
