RC1 note: the known stock controller fingerprint is also accepted as a candidate; all live geometry, command and collision checks remain mandatory. Stock compatibility is not physically validated.

K1 MAX CFS-C / DXC - STANDALONE MACRO & CALIBRATION PACK v1
For the validated rooted K1 Max, native Creality pressure probe (prtouch_v3),
Fluidd v1.38.2, existing Guppy Screen / calibration / Silk Handoff Guard / Tip Lab.

WHAT THIS CHANGES
-----------------
99 visible Fluidd macro shortcuts in seven separate configuration files.
One marked [include k1_macro_pack/*.cfg] block is added to printer.cfg.
Native modules already present: screws_tilt_adjust and save_variables.
One new pack-local offset.vars stores the paper-test print offset.
The native START_PRINT, END_PRINT, CANCEL_PRINT, CFS drivers, silk guard,
form_tip.json, path profile, Guppy, Fluidd, nginx and webcam bridge are not changed.
There is no new firmware, no shell-command plugin, no service daemon,
no printer firmware bytecode modification, and no automatic restart.
All movement commands use native Klipper/Creality operations, not FORCE_MOVE.

INSTALL (while completely idle; root SSH)
-----------------------------------------
Extract the ZIP into /usr/data so you have /usr/data/K1Max-Macro-Pack-v1.
    cd /usr/data/K1Max-Macro-Pack-v1
    PY=/usr/share/klippy-env/bin/python
    $PY install.py check
    $PY install.py install

Read the preflight result. STOP means nothing should be installed; send the
output instead of trying to bypass a failed check. WAIT means do not install
until the printer and CFS-C are idle. The installer checks the live API,
machine limits, pressure-probe configuration, existing CFS and Tip Lab
commands, original driver fingerprint, and config collisions. It backs up
printer.cfg, preserves ownership and mode, then adds a single include.

After installation, restart Klipper ONCE in Fluidd while idle. Run:
    $PY install.py status
Look for PASS: Macro Pack active; native screws and SAVE_VARIABLE registered.
Refresh Fluidd. The dashboard macro panel now lists the KMAX_* buttons.
This is not a new Fluidd interface. Use Fluidd Settings > Macros to create
categories and assign the macros (the MACRO_INDEX.txt lists the categories).
Names starting _KMAX are internal and should be hidden. No database edits
are made to automate categories.

FIRST CHECKS (do not start a print or run all calibration buttons together)
---------------------------------------------------------------------------
1. Click KMAX_DIAG_PRINTER, KMAX_Z_OFFSET_SHOW, KMAX_CFS_SLOT_STATUS.
2. KMAX_CFS_STATUS is a native read-only sensor query; run idle or paused,
   not during an active color change. Confirm the CFS sensor readings.
3. While idle, KMAX_MOVE_HOME_ALL; then verify short bed DOWN and UP moves.
   Bed UP is negative Z, toward the nozzle. Bed DOWN is positive Z.
   General Z jogs refuse travel outside 1..280 mm; maintenance stops at
   280 mm, below the configured limit of 305 mm. No commands seek end stops.
4. Home all, then KMAX_CAL_SCREW_PREVIEW CONFIRM=1. Verify alignment with
   the original four screw locations and no obstruction.
5. Proceed to the paper test or screw test only once the bed is clear.
Always supervise movement, probing, vibration tests and heaters physically.
Do not start a print until the paper test is finished or aborted.
Do not move with Fluidd or Guppy controls during the paper test.

M4 FOUR-SCREW BED TEST
----------------------
User confirmed original four K1 Max mounting locations and M4 x 0.7 screws:
 front-left 19,23 (reference); front-right 278,23;
 rear-right 248,272; rear-left 48,272 (mm, nozzle coordinates).
The positions match commonly used K1 Max Helper-Script geometry.
The configuration uses CW-M4 and a 10 mm travel height at 50 mm/s.
Verify physical alignment with the preview BEFORE actual probing.

Unload CFS filament, clean nozzle, clear plate; confirm settings and run:
    KMAX_CAL_SCREW_TEST CONFIRM=1 BED=58 NOZZLE=140
Native prep warms, homes, clears live mesh, invokes SCREWS_TILT_CALCULATE.
It reports measured height and suggested clockwise/counterclockwise turns
relative to the front-left screw. 00:15 is a quarter turn, not 15 full turns.
CW-M4 follows Klipper's convention for a right-hand thread; actual rotation
depends on whether you view/adjust the screw or a knob from below or above.
Make a small adjustment, confirm the direction by repeating the test, and
avoid forcing any screw; the macro does not turn screws or modify them.
Adjust until small differences remain, then KMAX_CAL_FULL_MESH.
The native pressure-probe screw module is present but its behavior on this
specific firmware is not yet physically tested. If it fails, stop and send
the console error. Do not download a replacement module or change firmware.
Do not save a new mesh or native tuning result without inspecting it.

PAPER Z-OFFSET TEST WITH NO PRINT RUNNING
-----------------------------------------
First unload CFS filament, clean the nozzle and ensure the print bed is
clear, seated, and unobstructed. Use a measured paper thickness or feeler
gauge. The default 0.100 mm is only an example; enter actual thickness.
Remove paper during homing/probing. Stay by the printer.
    KMAX_Z_PAPER_START CONFIRM=1 PAPER=0.100 BED=58 NOZZLE=140 MESH=1
This uses native G28 and a full bed mesh at the selected calibration
temperatures, then moves to center and a raised reference gap.
MESH=0 uses homing only, without compensation; MESH=1 (recommended) uses
a fresh full native mesh to approximate an actual print's conditions.
It does not save a new mesh automatically and does not alter the native
adaptive mesh routine used by START_PRINT.

Once the console reports the test position and candidate offset, insert the
paper. Use the eight KMAX_Z_BED_UP_... / KMAX_Z_BED_DOWN_... shortcuts.
Suffixes 005, 010, 025, 050 are 0.005, 0.010, 0.025, 0.050 mm.
UP raises the bed toward nozzle; DOWN lowers it. Start with larger steps
only when there is plenty of clearance, then use 0.005 mm as you approach
light paper drag. Never force, scrape or crush the paper. The paper moves
freely with a slight drag when correct. Nominal G-code position is limited
to Z 0.020..1.000 mm, and outside moves or offset changes invalidate the
test. If the target cannot be reached before the lower bound, stop and
inspect the setup; do not bypass it.

Formula: saved offset = observed G-code Z at slight drag - gauge thickness.
Example: at Z 0.035 mm with a 0.100 mm gauge, offset = -0.065 mm.
Actual first-layer flow/thermal conditions can still require fine tuning.

Accept:
    KMAX_Z_PAPER_ACCEPT CONFIRM=1
The macro retreats to Z10, saves that value in offset.vars, restores the
prior live homing offset, cools heaters, and reports the newly saved value.
Cancel:
    KMAX_Z_PAPER_ABORT
No new offset is saved. The test will refuse to continue when axes lose
homing (e.g. idle timeout). Abort before using other macros or starting a print.
    KMAX_Z_OFFSET_SHOW
shows both saved and active offsets. On a motion/probing error or any
unexpected behavior, STOP, use native TURN_OFF_HEATERS or emergency stop
as appropriate, inspect the machine and abort/rehome before trying again.
Pure Klipper macros cannot provide a finally-handler for every native
motion or heater error; do not leave an errored calibration unattended.

AUTOMATIC OFFSET AT EACH PRINT START
-------------------------------------
Your native START_PRINT explicitly resets G-code Z offset to 0 and performs
native adaptive bed mesh. Do not edit it or change the pressure-probe z_offset.
After successfully saving a value in the paper test, change ONE line in the
OrcaSlicer machine start G-code, after START_PRINT, initial T selection and
M109. Replace the hardcoded SET_GCODE_OFFSET Z=... MOVE=1 with:
    KMAX_Z_OFFSET_APPLY
See SLICER_START_CHANGE.txt for exact placement.
This uses the last saved offset as an absolute offset, not an additive
babystep. It requires XYZ homed and Z physically in 2..279 mm.
It is automatic for newly sliced prints containing this macro call.
Already sliced G-code must be resliced; do not rely on the old files.
Do not have both the new call and the old hardcoded offset command.

Alternatively seed a previously verified offset, if you want to print
before doing the paper test (example ONLY if still your known good value):
    KMAX_Z_OFFSET_SET VALUE=-0.065 CONFIRM=1
Then KMAX_Z_OFFSET_SHOW. Changes persist immediately with no Klipper restart.
Use the native Fluidd controls for small live print corrections as needed;
they do not change offset.vars automatically. Save an intentionally chosen
value between prints using KMAX_Z_OFFSET_SET, or rerun paper calibration.
If no valid saved value exists, KMAX_Z_OFFSET_APPLY intentionally refuses.

CFS-C / DXC CONTROLS
---------------------
All load/unload actions call your existing native CFS handlers, so existing
calibration, handoff guard, and material tip forming remain in control.
Each load requires a connected, idle box, occupied slot and clear cutter/DXC
sensors. Confirm=1 and temperature are used for operations that move filament.
Example: KMAX_CFS_LOAD_A CONFIRM=1 TEMP=220
KMAX_CFS_UNLOAD CONFIRM=1 TEMP=220; inspect after any failed unload.
A partially detected path may use native unload for recovery; a path with
both sensors clear is not forced through another unload by this pack.
No reset, feed-distance override, motor-force, cut-length change, firmware
restart of CFS, wheel zeroing or unguarded retry hidden in the macros.
Cutter open/close uses native commands only with both sensors clear. No
manual retraction while CFS is enabled. Use native unload instead.
Slot colors, native RFID refresh, read-only wheel/hardware/version/remaining
length, explicit refill policy and the existing Tip Lab test/save/undo/reload
are included, with guards. Tip edits and full material setup stay in Guppy
Tip Lab and native screens. Auto refill and ignore-color switching are never
enabled automatically. If changing these, inspect CFS material compatibility.
Native path calibration remains CFS_CAL_RUN. Resetting your working profile
is intentionally not a one-click shortcut.
The passive CAN recorder continues to use its proven root SSH controls:
    /usr/share/klippy-env/bin/python /usr/data/K1Max_CAN_Flight_Recorder.py start
    /usr/share/klippy-env/bin/python /usr/data/K1Max_CAN_Flight_Recorder.py status
    /usr/share/klippy-env/bin/python /usr/data/K1Max_CAN_Flight_Recorder.py stop
No shell-command plugin or root bridge is added to Fluidd. Native CAN
diagnostic readouts are available without the recorder.

PID / SHAPING / BELTS
----------------------
Run only idle, supervised, with nothing obstructing the toolhead.
Resonance and belt commands require home. The native resonance sweep uses
the configured 20..120 Hz range and center probe point. CoreXY belt A/B
commands request diagonal raw-data measurements per Klipper's documentation;
native firmware acceptance is not yet tested. They produce measurements, not
automatic belt tension changes or web-rendered plots.
PID calibration does not automatically write configuration. Review results
before KMAX_CAL_CONFIG_SAVE CONFIRM=1, which is the existing SAVE_CONFIG
command and restarts Klipper; it may save other pending changes too.
Keep ordinary fans under automatic control during printing; hotend fan is
not exposed as an override. Temperature defaults are suggestions only.
All tuning shortcuts change live values, not your slicer profiles.

UNINSTALL / STARTUP RECOVERY
-----------------------------
Before printing again, remove KMAX_Z_OFFSET_APPLY from your slicer profile
and restore your previously verified SET_GCODE_OFFSET line or other method.
While idle:
    cd /usr/data/K1Max-Macro-Pack-v1
    /usr/share/klippy-env/bin/python install.py rollback
Restart Klipper. Rollback only removes the exact pack include block and
preserves later changes to printer.cfg. Pack config files and offset.vars
remain on disk as an inactive archive. To reinstall, first move the inactive
/usr/data/printer_data/config/k1_macro_pack directory somewhere safe outside
config; installer will never overwrite the old saved values.
If startup fails so Klipper cannot report normal ready status, verify
physically there is no print or movement, then use:
    /usr/share/klippy-env/bin/python install.py rollback --recover
Restart Klipper while idle. Backups are in /usr/data/.k1-macro-pack-backups.
If the exact marker was changed by a later config edit, rollback stops.
Remove only [include k1_macro_pack/*.cfg] after verifying the backup, not
other printer settings. Do not copy an old entire printer.cfg over newer
configuration without understanding the changes.

VALIDATION AND REFERENCES
--------------------------
Offline: all 99 visible macros compiled/rendered with Klipper-compatible
Jinja delimiters; mock motion paths, paper math/save/abort, printing and
CFS interlocks, bounds, exact native CFS command parameters, installer and
rollback tested. Exact uploaded audit and native CFS fingerprint checked.
No actual hardware motion, heaters, printer network writes or Klipper
startup test were executed by the developer. First activation is a staged
physical verification on your printer. Run self_test.py with Jinja2 if desired.
Research and functional inspiration:
  https://github.com/ballaswag/guppyscreen
  https://helixscreen.org/guide/calibration/
  https://helixscreen.org/guide/settings/printing/
  https://wiki.zmod.link/Calibrations/
  https://wiki.zmod.link/SetupCalibrations/
  https://github.com/Guilouz/Creality-Helper-Script
  https://www.klipper3d.org/Manual_Level.html
  https://www.klipper3d.org/Measuring_Resonances.html
No other printer's hardware or macro source was blindly installed.
