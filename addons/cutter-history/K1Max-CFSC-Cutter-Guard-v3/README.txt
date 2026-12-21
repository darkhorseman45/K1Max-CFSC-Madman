ALLIANCE ELECTRONICS | CFS-C CUTTER GUARD V3
Interrupted cutting sequence recovery and verified feed gating
Hardware trial for the exact V2 installation on the K1 Max CFS-C / DXC.

IMPORTANT: This is not a whole-printer or Guppy update. Do not install
while printing, paused, calibrating, preloading or with filament trapped.
The operator must have safely cleared the previous fault, removed
filament from the common path and reassembled the cutter before testing.

WHAT THE DECEMBER 20 LOG AND NATIVE DRIVER SHOW
The reviewed native bytecode (SHA256 4ab6afde...69a5) first returns
material to the cutter sensor (stage 1), moves LEFT, sends filament to
the cutter (stage 3), and only on success commands the RIGHT cut stroke.
For a non-OK stage 3 result it raises an ActionError before RIGHT.
The actual log showed 0x0c during C load/head detection, followed by
0x1a during this stage-3 recovery sequence. LEFT was verified; the
cutter filament sensor was occupied and the DXC sensor was clear.
The exact meaning of these CFS firmware status codes is not assumed.

WHAT V3 CHANGES
* Before every guarded native load and unload, and after each successful
  native operation, verify RIGHT with two fresh readings. This includes
  the internally retried operations during multi-color prints.
* Keep V2 checks before each actual native feed/retract/cutter boundary.
  RIGHT is the normal feed/retract/home endpoint. LEFT is deliberately
  required for the native cutting stage 3 only, NOT for normal load.
* Intercept the observed stage-3 failure (0x1a) before the native retry.
  If cutter and DXC sensors are both freshly clear, CFS is connected
  and not preloading, endpoint is stable, and the per-tool-change
  recovery budget is available, issue at most one qualified native
  absolute RIGHT command. Require two confirming position readings
  and a subsequent clear-path check. Preserve the original error
  status, so Creality's native retry logic—not this guard—owns retry.
* If either filament sensor is occupied, native state is ambiguous,
  endpoint reports are contradictory/unstable, the CAN request fails
  or recovery fails, latch the fault immediately; no forced cutter
  stroke and no further guarded feed/retract command. Do not blindly
  cut or retract across trapped filament. In the reported occupied
  case V3 still pauses; it cannot safely promise unattended recovery.
* Repeated stage-5 polls now make two immediate fresh endpoint queries
  in the stable case instead of adding an artificial 100 ms settling
  delay every time. New stages, all cutter movements, mismatches and
  recovery still use full spaced verification. This reduces added host
  latency, but does not prove latency caused the earlier 0x0c.
* Native load's absolute-home correction is routed through the
  verified empty-path recovery path, rather than moving unconditionally.
* Additional status fields: interrupted_cuts, interrupted_homes,
  last_cut_failure, fast_poll_checks; existing console commands remain.

The guard is host-side. It cannot guarantee physical blade alignment
if an endpoint switch gives misleading feedback, nor stop already
running independent CFS firmware motions. It does not override the
native firmware's heater, motor or safety limits. Never force a blade
or run with exposed moving mechanisms. Do not simulate a jam.

UNCHANGED
Guppy, Fluidd, graphics, tip profiles, Wi-Fi, calibration, 35 mm cutter
retraction and 6 mm DXC post-feed remain untouched. Only the marked
Python guard block in the existing calibration addon is replaced.

INSTALL
1. Confirm idle, empty path and reassembled mechanism. In Fluidd:
     CFSC_CUTTER_STATUS
   Expected: position=1, cutter filament=0, head filament=False,
   latch=clear. If needed use the existing idle/empty-path command
   CFSC_CUTTER_MOVE POSITION=RIGHT only after clearing the obstruction.
2. Extract this zip under /usr/data. In PuTTY run:
     cd /usr/data/K1Max-CFSC-Cutter-Guard-v3
     sha256sum -c SHA256SUMS
     python3 install.py check
     python3 install.py install
3. If both passed, while still idle:
     python3 install.py check && /etc/appetc/init.d/CS55klipper_service restart
   Wait for Klipper and CFS to finish startup; the full host service
   restart is required to reload the Python addon.
4. Verify:
     python3 install.py status
   Expect running guard version 3. Then:
     CFSC_CUTTER_STATUS
   Verify position=1 and latch=clear. If not, investigate; do not bypass.

VALIDATION
Run the normal empty-path verification, then load/unload one slot at
a time with all covers installed, then a short supervised multicolor
job. No unverified firmware commands or intentional jams.
To view recovery logs:
     grep 'MADMAN CUTTER GUARD' /usr/data/printer_data/logs/klippy.log | tail -n 70
Status (SSH, read only):
     curl 'http://127.0.0.1:7125/printer/objects/query?cfsc_cutter_guard'
INTERRUPTED = native stage 3 failed.
INTERRUPTED HOME VERIFIED = home confirmed and native failure preserved.
HOLD = fault latched; do not repeatedly resume. Clear fault before new test.

ROLLBACK
While idle, path empty, fault cleared and home verified:
     python3 install.py restore
     python3 install.py check && /etc/appetc/init.d/CS55klipper_service restart
Installer retains the exact prior addon at:
 /usr/data/GuppyScreen-CFS-C-Calibrator/cfsc_calibration.py.before-madman-cutter-v3
Unknown driver or source checksums cause refusal without modifications.
If Klipper cannot connect, keep the backup and provide the error;
do not force restore past runtime checks.

TEST STATUS
Host mock tests cover unchanged native moves, the specific stage-3
failure with an occupied cutter, qualified empty recovery, preserved
native failure and subsequent retry, feed gating, reduced repeated
poll delays, conflicting/invalid reads, failed ACK, recovery budget,
sensor changes, manual commands, and exact V2 source replacement.
These are simulated tests, not hardware validation. V3 is a separate
trial package; the earlier RC3 release is not represented as validated
for this failure.
