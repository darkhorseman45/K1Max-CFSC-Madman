#!/bin/sh
# Host test against the retained GuppyScreen source checkout; no printer I/O.
set -eu
[ "$#" -eq 1 ] || { echo "Usage: $0 /path/to/GuppyScreen-CFS-C-source"; exit 2; }
S=$(realpath "$1"); HERE=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
OUT=$(mktemp); trap 'rm -f "$OUT"' EXIT
g++ -std=c++17 -I"$HERE/source-overlay/src" -I"$S/src" -I"$S/libhv/include" "$HERE/test-wipe-guide.cpp" -o "$OUT"
"$OUT"
