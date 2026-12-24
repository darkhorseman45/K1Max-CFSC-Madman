#!/bin/sh
# Sick Fish Barracuda live layer preview; display binary only.
set -eu
P=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
B=/usr/data/GuppyScreen-CFS-C-FB1-Boot
D="$B/live-preview-r1-backup"
BASE=0fa3d03690163df1acce38f26f78809c9ba1b45cc543b02a1a8e3715b0d9c8fc
NEW=cbbf215ee60c4028aa28601e9e4fe7f6c97c0579e9ac556c414893ff93da1017
fail(){ echo "STOP: $*" >&2; exit 1; }
hash(){ sha256sum "$1" | awk '{print $1}'; }
running(){ pidof guppyscreen >/dev/null 2>&1; }
pair(){ [ -f "$1/guppyscreen" ] && [ -f "$1/binary.sha256" ] && [ "$(hash "$1/guppyscreen")" = "$2" ] && [ "$(cat "$1/binary.sha256")" = "$2  guppyscreen" ]; }
[ -d "$B" ] || fail "Guppy directory missing."
CUR=$(hash "$B/guppyscreen")
ACTION=${1:-install}
case "$CUR" in
 "$BASE") INSTALLED=no;;
 "$NEW") INSTALLED=yes;;
 *) fail "Unrecognized Sick Fish Barracuda binary: $CUR. No files changed.";;
esac
if [ "$ACTION" = status ]; then
 echo "Sick Fish Barracuda Live Preview R1 installed: $INSTALLED"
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
  SOURCE="$P/guppyscreen"; TARGET="$NEW";;
 restore)
  [ "$INSTALLED" = yes ] || fail "Already on original Sick Fish Barracuda."
  pair "$D" "$BASE" || fail "Original binary backup missing or invalid."
  SOURCE="$D/guppyscreen"; TARGET="$BASE";;
 *) fail "Use install, status, or restore.";;
esac
[ "$(hash "$SOURCE")" = "$TARGET" ] || fail "Unexpected payload."
python3 -B "$B/preflight.py"
# Preserve the exact installed binary, including the checksum record.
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
  echo "PASS: Sick Fish Barracuda live preview $ACTION complete. No Klipper restart or config change."
  exit 0
 fi
fi
echo "Display replacement failed; restoring previous files." >&2
if running; then sh "$B/stop-fb1-trial.sh" || fail "Could not stop display; backup: $D"; fi
cp -p "$T/guppyscreen" "$T/binary.sha256" "$B/"
if [ "$WAS_RUNNING" = yes ]; then sh "$B/start-fb1-trial.sh" || true; fi
fail "Previous display files restored."
