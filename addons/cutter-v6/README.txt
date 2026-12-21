ALLIANCE ELECTRONICS | CFS-C CUTTER SIMPLE V6
V5 native cutter sequencing, plus operator-initiated paused-print recovery.

INSTALLATION (one-time Klipper restart required; not a hot patch)
With printer idle and transport empty, extract to /usr/data:
    cd /usr/data/K1Max-CFSC-Cutter-Simple-v6
    sha256sum -c SHA256SUMS
    python3 install.py install
    /etc/appetc/init.d/CS55klipper_service restart
After startup:
    python3 install.py status
Expected version=6. This upgrade changes only the appended cutter guard,
not box.cfg, cutter timing, spool/color mappings, Guppy or the DXC profile.

RECOVERY IN A FUTURE PAUSED PRINT
When a load failed after the previous slot was successfully unloaded:
1. Leave the print paused. Verify the nozzle is parked at a safe purge
   location clear of the model. Clear the partial filament safely and
   confirm the target spool is available; cutter and DXC must both be
   empty and the five-way paths must be clear. Do not handle hot or moving
   parts. Never force filament against an obstructed blade.
2. Run in Fluidd:
       CFSC_RECOVER_LOAD CONFIRM=1
   Automatically uses the actual native last attempted slot.
   Optional explicit target TNN=T1A must match that native target.
3. If successful, the console reports both sensors and RIGHT verified,
   latch clear and print STILL PAUSED. Inspect the loaded filament and
   purge, then issue RESUME only when ready.
4. If the command is blocked, inspect its reason. If native loading
   fails again, it re-latches; clear the cause before another attempt.
   It does not automatically cut, re-feed or resume a failed operation.

RECOVERY BEHAVIOR
Uses native Tn_action, which is also the native paused-print resume
handler's filament retry path. Keeps the original pause state and
G-code modes (RESTORE_GCODE_STATE MOVE=0), no forced homing or added
cutter cycle if already RIGHT. One RIGHT command only if necessary and
all paths confirmed empty. Normal V5 print sequence unchanged.
Does not reset or falsify native last_finish_tnn: if the last native
unload was not completed, the recovery command is blocked. It does
not recover a print if Klipper restarted or lost motion coordinates.
No override of real sensor faults. No automatic RESUME.

TESTED OFFLINE
20 unit tests passed (including paused recovery, occupied path rejection,
correct target, failed-load re-latch and state preservation).
81 nominal G-code transition mock replay and final unload passed; same
V5 native movements, no forced homes. Mocked native operations only.
Physical operation, print quality and actual pause/resume behavior
remain to be validated on the printer.

ROLLBACK while idle and path clear:
    python3 install.py restore
    /etc/appetc/init.d/CS55klipper_service restart
