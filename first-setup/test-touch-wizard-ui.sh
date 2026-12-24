#!/bin/sh
# Headless real LVGL tests, using the verified published RC5.5 source archive.
set -eu
[ "$#" -eq 2 ] || { echo "Usage: $0 RC5.5.zip work-dir"; exit 2; }
HERE=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
ARCHIVE=$(realpath "$1")
echo "3968e6893644227c2159e28ddd408346dcab0124c54196e337d7304bdfee45fa  $ARCHIVE" | sha256sum -c -
mkdir "$2"
WORK=$(realpath "$2")
unzip -p "$ARCHIVE" Alliance-K1Max-CFSC-Release-RC5/source/GuppyScreen-source.tar.gz | tar -xzf - -C "$WORK"
S="$WORK/GuppyScreen-CFS-C-source"
cp "$HERE/source-overlay/src/touch_alignment.cpp" "$HERE/source-overlay/src/touch_alignment.h" "$S/src/"
mkdir "$WORK/obj"
export S WORK
find "$S/lvgl/src" -name '*.c' -print0 | xargs -0 -P 4 -n1 sh -c 'f="$0"; n="${f#"$S/"}"; n=$(printf "%s" "$n" | tr / _); gcc -std=gnu99 -w -O0 -I"$S" -I"$S/lvgl" -c "$f" -o "$WORK/obj/$n.o"'
g++ -std=c++17 -O0 -I"$S" -I"$S/lvgl" -I"$S/src" -I"$S/libhv/include" -I"$S/spdlog/include" "$HERE/test-touch-wizard-ui.cpp" "$S/src/touch_alignment.cpp" "$WORK"/obj/*.o -pthread -lm -o "$WORK/test-touch"
cd "$WORK"
./test-touch
