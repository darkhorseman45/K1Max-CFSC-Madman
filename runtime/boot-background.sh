#!/bin/sh
set -eu
B=/usr/data/K1Max-CFSC-Release
G=/usr/data/GuppyScreen-CFS-C-FB1-Boot
# Conservative release: wait until native services and calibration are ready.
# The historic early-boot Guppy is still included, but not the default.
python3 "$B/control.py" wait
[ -f "$B/enabled" ] || exit 0
sh "$B/start-web.sh"
sh "$G/start-fb1-trial.sh"
