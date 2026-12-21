#!/bin/sh
# Explicit opt-in after core activation and successful physical checks.
set -eu
HERE=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
[ "${1:-}" = --confirm-tested ] || { echo 'Run only after physically testing the core: sh install-extras.sh --confirm-tested'; exit 1; }
[ "$(id -u)" = 0 ]
B=/usr/data/K1Max-CFSC-Release
PY=/usr/share/klippy-env/bin/python
python3 "$B/control.py" idle
cd "$HERE/optional/K1Max-Macro-Pack-v1"
"$PY" install.py check
"$PY" install.py install
# Macro pack edit completed; restart only now, when idle, to load native macros.
python3 "$B/control.py" idle
/etc/appetc/init.d/CS55klipper_service restart
python3 "$B/control.py" wait
"$PY" install.py status
python3 "$HERE/tests/check-profile.py" active
cd "$HERE/optional"
python3 K1Max_Fluidd_Macro_Organizer.py check
python3 K1Max_Fluidd_Macro_Organizer.py apply
echo 'Macro pack including wipe/purge and Fluidd categories installed. Refresh Fluidd and review before operating.'
