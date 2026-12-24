#!/bin/sh
# Linux PC, exact published manual RC5.5 archive + exact GCC 7.2.0 toolchain bin directory.
set -eu
[ "$#" -eq 3 ] || { echo "Usage: $0 RC5.5.zip MIPS_TOOLCHAIN_BIN WORK_DIR"; exit 2; }
HERE=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
ARCHIVE=$(realpath "$1")
TOOLCHAIN=$(realpath "$2")
WORK="$3"
echo "3968e6893644227c2159e28ddd408346dcab0124c54196e337d7304bdfee45fa  $ARCHIVE" | sha256sum -c -
mkdir "$WORK"
WORK=$(realpath "$WORK")
unzip -q "$ARCHIVE" -d "$WORK"
D="$WORK/Alliance-K1Max-CFSC-Release-RC5"
tar -xzf "$D/source/GuppyScreen-source.tar.gz" -C "$WORK"
cd "$WORK/GuppyScreen-CFS-C-source"
for x in barracuda-u17 barracuda-u23 sick-fish-u24 sick-fish-u25 live-preview-r1; do
    cp -a "$D/source/$x/source-overlay/." ./
done
cp "$D/addons/print-preview/source/print_status_panel.h" src/
cp "$D/addons/english-console/source/alliance_english_console.h" src/
patch -p1 < "$D/addons/english-console/source/console-panel.patch"
cp -a "$HERE/source-overlay/." ./
sed -i 's/GUPPYSCREEN_VERSION=0.0.21-CFSC$/GUPPYSCREEN_VERSION=0.0.21-CFSC-ALLIANCE-BARRACUDA-U25/' build-cfsc.sh
export PATH="$TOOLCHAIN:$PATH"
# Reproduce the only embedded build date/time strings.
export SOURCE_DATE_EPOCH=1798114742
JOBS=6 sh build-cfsc.sh
mips-linux-gnu-strip --strip-unneeded -o "$WORK/new-screen" build/bin/guppyscreen
(cd "$WORK" && sha256sum -c "$HERE/screen-r11.sha256")
