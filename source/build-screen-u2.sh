#!/bin/sh
# On a Linux build PC, not on the K1 Max.
# Usage: sh build-screen.sh /path/GuppyScreen-source.tar.gz /path/to/toolchain/bin
set -eu
[ "$#" -eq 2 ] || { echo "Usage: sh build-screen.sh SOURCE_ARCHIVE TOOLCHAIN_BIN"; exit 2; }
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ARCHIVE=$(realpath "$1")
TOOLCHAIN=$(realpath "$2")
echo "0b6a8b42034d94e2a2a4cde813b5d84b9cd2e3de6f812f5543de5028444476af  $ARCHIVE" | sha256sum -c -
[ -x "$TOOLCHAIN/mips-linux-gnu-g++" ] || { echo "Exact Guppy MIPS compiler missing"; exit 1; }
export PATH="$TOOLCHAIN:$PATH"
WORK="$HERE/build-work-u2"
[ ! -e "$WORK" ] || { echo "Build directory exists; preserve or rename it before retry"; exit 1; }
mkdir "$WORK"
tar -xzf "$ARCHIVE" -C "$WORK"
cd "$WORK/GuppyScreen-CFS-C-source"
cp "$HERE"/tiplab-u2-overlay/src/cfs_tip_lab_panel.h src/
cp "$HERE"/tiplab-u2-overlay/src/cfs_tip_lab_panel.cpp src/
cp "$HERE"/tiplab-u2-overlay/src/tip_lab_unload_model.h src/
cp "$HERE"/tiplab-u2-overlay/src/tip_lab_keypad.h src/
cp "$HERE"/tiplab-u2-overlay/src/setting_panel.h src/
cp "$HERE"/tiplab-u2-overlay/src/setting_panel.cpp src/
sed -i 's/GUPPYSCREEN_VERSION=0.0.21-CFSC/GUPPYSCREEN_VERSION=0.0.21-CFSC-TIPLAB-U2/' build-cfsc.sh
sh build-cfsc.sh
test -s build/bin/guppyscreen
file build/bin/guppyscreen
sha256sum build/bin/guppyscreen
cp build/bin/guppyscreen "$HERE/guppyscreen-tiplab-display"
mips-linux-gnu-strip --strip-unneeded "$HERE/guppyscreen-tiplab-display"
echo "Built: $HERE/guppyscreen-tiplab-display"
echo "Do NOT replace the active display until the target binary and launch wrapper are verified."
