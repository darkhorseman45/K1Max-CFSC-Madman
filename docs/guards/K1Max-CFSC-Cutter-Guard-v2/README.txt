MADMAN INDUSTRIES | CFS-C CUTTER GUARD V2 - AUTOMATIC ENDPOINT RECOVERY
Hardware trial for Tony's verified RC2 + Cutter Guard V1 installation.

What changed
V1 requires two consecutive native position readings to confirm the
intended cutter endpoint and latches a fault if that fails. V2 retains
those checks and adds one qualified automatic attempt to move to the
same intended endpoint. It uses the native absolute motor command
already tested with CFSC_CUTTER_MOVE, not a blind toggle, a new cut
stroke, a raw CAN frame, or a forced filament motion.

Recovery is considered only during the reviewed native load/unload
sequence, including Tn_action color changes, when five fresh position
queries do not confirm the expected endpoint and the final three agree
on a valid but wrong position (0 or the opposite endpoint). Both switches,
unrecognized/oscillating readings, native move errors, and CAN errors
do not authorize extra movement. Both cutter and DXC filament sensors
must be freshly clear twice, CFS-C must be connected and not preloading,
and position must still be the same before the extra motion. The
upstream five-way sensor may legitimately contain the selected spool's
filament during native return-to-cut; it is not treated as proof that
the cutter itself is clear. A successful extra native absolute command
must then pass two consecutive endpoint reads and another clear-path
check before the awaiting native sequence continues. No explicit RESUME
command is sent. If any check fails, the native error/pause path is
retained and the V1 latch blocks subsequent native load/unload attempts.
One extra movement maximum across an entire native Tn_action, including
its internal retries; standalone native load/unload each get one
attempt. An already paused/failed job is not automatically restarted.

A physical obstruction can still present a false correct endstop state.
Neither firmware readback nor these sensor checks independently proves
absolute blade displacement/physical clearance. V2 does not override
mechanical limits, blade speed, firmware protection, or autonomously
running CFS firmware logic. Do not simulate a jam or obstruct a blade
to test recovery. If a blade is scraping or stuck, stop and disconnect
power before inspection. Do not use restart to bypass a fault.

Install (printer idle, no paused print, preload checks complete)
Unzip into /usr/data/K1Max-CFSC-Cutter-Guard-v2.
  cd /usr/data/K1Max-CFSC-Cutter-Guard-v2
  python3 install.py check
  python3 install.py install
  python3 install.py check && /etc/appetc/init.d/CS55klipper_service restart

Wait for Klipper and CFS startup. A full service restart is needed,
not merely FIRMWARE_RESTART on the printer. Then check:
  python3 install.py status
Expected Running guard version 2. The V1 checksum in the installer is
exactly 5bab136d460d948f31c9c0937f31e076aa31b5b9f9aee8cc60c00adc187633e6
as reported from the printer. If any checksum is different, no upgrade
is attempted. The installer changes only the marked guard block and
leaves the existing calibration, Tip Lab, silk guard, 35 mm cutter
length, 6 mm DXC feed, Guppy, native driver, profile, and config intact.

Validation
CFSC_CUTTER_STATUS still reports endstop and filament states and latch;
new recoveries=successful/attempted count is included, since host restart.
CFSC_CUTTER_MOVE POSITION=LEFT and POSITION=RIGHT remain available only
idle with an empty filament path. CFSC_CUTTER_VERIFY POSITION=RIGHT or
LEFT is read-only. First repeat the unloaded native endpoint test; then
test all slots' loads/unloads, then a short supervised color-change print.
Do not intentionally cause a cutter fault. If a fault naturally occurs:
  grep 'MADMAN CUTTER GUARD' /usr/data/printer_data/logs/klippy.log | tail -n 50
RECOVERY = one attempt authorized
RECOVERED = verified success; native sequence continuing
HOLD = a fault latched; inspect before further actions.

Rollback to V1
  python3 install.py restore
  python3 install.py check && /etc/appetc/init.d/CS55klipper_service restart
Restore only with printer idle and cleared fault. The original V1
addon is preserved at:
  /usr/data/GuppyScreen-CFS-C-Calibrator/cfsc_calibration.py.before-madman-cutter-v2
If Klipper cannot connect, provide the Startup/log error; don't force a
restart or bypass the checks. No changes to box.cfg are made by V2.

Verification: 20 host mock tests passed including normal color changes,
qualified right/left recovery, budget across both unload and load, no
retry for occupied sensors, preloading, contradictory or unstable
position, failed ACK and CAN failure, sensor changes before/after retry,
latch on failed recovery, no manual motion in active print, and exact
V1-to-V2 source replacement. Actual printer validation of V2 is pending.
