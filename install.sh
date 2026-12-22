#!/bin/sh
# One entry point for existing and fresh installations.
set -eu
HERE=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
[ "$#" -gt 0 ] || { echo 'Read QUICK-START.md; use audit, check, install, activate, extras, wifi-enable, upgrade-check, upgrade, upgrade-status, upgrade-restore, companions, cutter-status, purge-position-check, purge-position, updater-enable, update-check, update, update-restore.'; exit 2; }
G=/usr/data/GuppyScreen-CFS-C-FB1-Boot
B=/usr/data/K1Max-CFSC-Release
case "$1" in
 backup-install) exec python3 -B "$HERE/addons/system-backup/install.py" install;;
 backup-status) exec python3 -B "$HERE/addons/system-backup/install.py" status;;
 backup-restore) exec python3 -B "$HERE/addons/system-backup/install.py" restore;;
 purge-position-check) exec python3 -B "$HERE/addons/purge-position/purge-position.py" check;;
 purge-position) exec python3 -B "$HERE/addons/purge-position/purge-position.py" install;;
 memory-install) exec sh "$HERE/runtime/memory-tune.sh" install;;
 memory-status) exec sh "$HERE/runtime/memory-tune.sh" status;;
 memory-restore) exec sh "$HERE/runtime/memory-tune.sh" restore;;
 updater-enable) exec python3 -B "$HERE/addons/direct-update/install-u22-existing.py";;
 update-check) exec python3 -B "$HERE/runtime/auto-update.py" check;;
 update) exec python3 -B "$HERE/runtime/auto-update.py" install;;
 update-restore) exec python3 -B "$HERE/runtime/auto-update.py" restore;;
 cutter-status) echo "Use KMAX_CFS_STATUS in the printer console; legacy cutter guards are not required.";;
 companions)
   python3 -B "$HERE/upgrade/check-idle.py"
   if grep -q 'BEGIN ALLIANCE_HEADER_BUTTON_V2' /usr/data/fluidd/guppy-screen-link.css &&
      grep -q 'BEGIN ALLIANCE_HEADER_BUTTON_V2' "$G/update-center-tool/patches/guppy-screen-link.css"; then
      echo 'Header V2 already present; checking its integrity.'
   else
      python3 -B "$HERE/addons/fluidd-header/header_patch.py" install
   fi
   python3 -B "$HERE/addons/fluidd-header/Alliance-U17-Header-Button-Fix.py" install
   python3 -B "$HERE/addons/camera-on-demand/install-camera.py" install
   echo 'Companions staged. Refresh Fluidd; reboot when idle/cool if camera update is new.'
   ;;
 upgrade-check) exec sh "$HERE/upgrade/install-alliance-u17.sh" check;;
 upgrade) exec sh "$HERE/upgrade/install-alliance-u17.sh" install;;
 upgrade-status) exec sh "$HERE/upgrade/install-alliance-u17.sh" status;;
 upgrade-restore) exec sh "$HERE/upgrade/install-alliance-u17.sh" restore;;
 upgrade-finish) exec sh "$HERE/upgrade/install-alliance-u17.sh" finish;;
 activate) exec sh "$B/start-passive.sh";;
 extras) shift; exec sh "$HERE/install-extras.sh" "$@";;
 wifi-enable)
   [ "$(id -u)" = 0 ] && [ -f "$B/enabled" ] || { echo 'STOP: fresh RC4 installation required. Existing users retain their own network setup.'; exit 1; }
   python3 -B -c 'import sys;sys.path.insert(0,"/usr/data/GuppyScreen-CFS-C-FB1-Boot");from importlib.machinery import SourceFileLoader;SourceFileLoader("wifi_idle",sys.path[0]+"/wifi-check-idle.py").load_module().query(False)'
   python3 -B "$G/wifi_static.py" check
   [ ! -e "$G/wifi-network.disabled" ] || { echo 'STOP: disabled manager requires review';exit 1; }
   umask 077
   touch "$G/wifi-network.enabled"
   sh "$G/wifi-network-start.sh" start
   echo 'Wi-Fi profile manager started; current DHCP unchanged. Select System > Wi-Fi > IP configuration to test and save a static profile.'
   ;;
 audit|check|install) exec /usr/bin/python3 "$HERE/install-release.py" "$@";;
 *) echo 'Unknown action. Read QUICK-START.md.'; exit 2;;
esac
