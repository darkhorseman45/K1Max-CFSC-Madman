MADMAN INDUSTRIES | CFS-C CUTTER GUARD v1 (HARDWARE TRIAL)
K1 Max / existing Guppy Barracuda calibration installation

WHY
The reviewed native extrude_material reads the cutter switch and requests
RIGHT only if the readback is LEFT (2). Other states fall through to
"cut home succeed"; a RIGHT move acknowledgement is not followed by a
position query. Native cut stage 1 (left) and 2 (right) also check only the
command's return status. Our archived native driver identifies 0=neither,
1=RIGHT, 2=LEFT, 3=both. Stage 3 of the native box return sequence sends
material to the cutter while left is expected; stage 2 of the cutter
sequence returns right. Do not invert those roles. The native "cut down"
operation is not equivalent to permanently closing the filament passage.

The new version requires two consecutive fresh endpoint reads before
native filament feed/retract and after native cutter strokes in normal
load/unload, including automatic Tn color changes and calibration loads.
Neither-switch (0) can settle for a short bounded period; both-switch
(3), communication failure, wrong endpoint, or failed action holds
the operation. The in-memory latch prevents repeated native load/
unload attempts from moving filament after a failed cutter check.
Native error/retry/pause handling is retained; no extra cutter strokes
are added during automatic colors, no raw CAN frames are sent, no
acknowledgements are fabricated, and the existing silk handoff and 6 mm
DXC feed selection remain intact. Manual absolute movement uses the
native command and verifies the endpoint afterward.

LIMITATIONS
This is a version-locked hardware trial, not a firmware replacement or
a validated production update. The physical passage cannot be proved
open if an endstop reports a false position. The guard does not measure
absolute blade displacement or prevent every autonomous motor action
in CFS firmware, and it does not replace the cover/endstop or heater
protections. It cannot diagnose blade debris. A photo/inspection of
the clear path at both endpoints is still necessary. Never reach into
the mechanism while it is powered. Clean with power disconnected.
The guard does not modify existing Guppy buttons, UI, Fluidd, profile,
form_tip JSON, native bytecode, network, startup or wipe/purge settings.
Scope is native controller extrude_material/retrude_material, not all
diagnostic/manual/boot commands. It only supports the fingerprint of
the archived 6mm DXC driver (4ab6afde...), not every .26/.27 installation.
A restart clears the in-memory latch; do not restart to bypass a fault.

INSTALL
Unzip into /usr/data/K1Max-CFSC-Cutter-Guard-v1. Finish/cancel any print,
let CFS preloading finish, and perform a normal unload. With printer
idle, execute via SSH:

  cd /usr/data/K1Max-CFSC-Cutter-Guard-v1
  python3 install.py check
  python3 install.py set-35
  python3 install.py install

Each operation is independent. To isolate variables, you can do set-35,
restart/test, then install and restart/test. The 35 mm value is supported
by a third-party original-reference config, not a certified factory
value for every firmware. It changes only retrude_cut_material_length:
37 -> 35; all other calibration and configuration lines are retained.
The installer validates exact native and addon checksums; no override
for mismatched versions. It only changes disk files, preserves permissions
and the previous files, and doesn't restart Klipper. On a STOP message
do not force the install: send the output. If both operations succeeded,
restart Klipper once via Fluidd while idle. Wait for CFS checks.
Then run:
  python3 install.py status

Expected: guard on disk True; running guard version 1; 35 mm on disk.
The runtime native unload will read 35 from the restarted config.

CONSOLE COMMANDS (Fluidd)
  CFSC_CUTTER_STATUS
    Read current switch and both filament sensors and latch; no move.
  CFSC_CUTTER_VERIFY POSITION=RIGHT
  CFSC_CUTTER_VERIFY POSITION=LEFT
    Read-only; two matching samples required. Can be invoked within
    a print/job, but a verification error interrupts the calling
    sequence. Do not insert this into slicer toolchange scripts;
    the guard already checks native transitions at the correct steps.
  CFSC_CUTTER_MOVE POSITION=LEFT
  CFSC_CUTTER_MOVE POSITION=RIGHT
    Absolute native motor command; accepted only idle, not paused,
    not calibrating/preloading, five-way path empty, cutter/head both
    clear. No manual cutter moves during an active color change.
    Verified RIGHT clears the guard's latch; LEFT does not.
    Do not use MOVE to try to free trapped filament. If blocked,
    inspect/unload safely with power disconnected as appropriate.

FIRST TEST
With the filament path empty, printer idle, covers in normal positions:
  CFSC_CUTTER_STATUS
  CFSC_CUTTER_MOVE POSITION=LEFT
  CFSC_CUTTER_VERIFY POSITION=LEFT
  CFSC_CUTTER_MOVE POSITION=RIGHT
  CFSC_CUTTER_VERIFY POSITION=RIGHT
Observe the blade alignment without touching the mechanism. If actual
position disagrees with reported state, stop; software cannot infer
a false endstop report. Next, supervised idle load/unload on all four
slots. Then a short supervised color-change print. Do not run a long
unattended print until it passes. On failure, give us the exact result
of STATUS and log lines:
  grep 'MADMAN CUTTER GUARD' /usr/data/printer_data/logs/klippy.log | tail -n 40
Let the native fault/pause handling act; do not repeatedly resume or
bypass a latch. Cancel if a safe path cannot be restored.

ROLLBACK (when idle)
  python3 install.py restore
  python3 install.py restore-length
Restart Klipper while idle. These commands restore only the matching
calibration addon and 37 mm setting; you may choose either separately.
Backups:
  /usr/data/GuppyScreen-CFS-C-Calibrator/cfsc_calibration.py.before-madman-cutter-v1
  /usr/data/printer_data/config/box.cfg.before-madman-35mm-v1
If Klipper is halted during startup, do not force the idle checks.
With print cancelled and heaters off, the original addon can be
restored from its preserved backup; contact us with the failure log.

TESTS
Host mock tests: normal native cycle, neither/both switches, wrong
endpoint despite ACK, failed ACK, readback failure, consecutive
samples, latch suppressing retries, manual move restrictions, read-only
verify, exact baseline transforms and 37-to-35 isolated config edit.
Real printer test pending. Source and mock tests are included.
