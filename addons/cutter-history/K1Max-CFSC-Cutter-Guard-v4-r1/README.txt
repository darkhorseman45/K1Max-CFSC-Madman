ALLIANCE ELECTRONICS | CFS-C CUTTER GUARD V4-R1
Positive native RIGHT home, cut-return settling, pullback verification
Revised after replay of the 81-change 5h06m G-code.
Install on V3 (not on the original V4 trial).
Hardware trial for the reviewed V3 K1 Max CFS-C / DXC installation.

WHY V4
The longer December 20 multicolor print failed first at native slot A
stage 5 (0x0c). V3 had read RIGHT but the native retry then returned
material, moved LEFT and tried stage 3 (0x1a). It stopped with LEFT
reported, optical cutter sensor occupied, DXC sensor clear. The operator
reported a clean-cut 68.8 mm protrusion from the CFS-to-cutter tube
after disconnecting it, earlier shavings, and that stock CFS-C behaved
differently. Short test prints passed. The current symptom is stopping,
not ongoing grinding. These observations do not establish the exact
mechanical blade location at the first fault or the true required
pullback length; the 68.8 mm is not an automatic calibration value.

V3 could replace a native requested RIGHT movement with an endpoint
verification only. V4 restores the actual qualified native RIGHT
command for that request, and issues one proactive absolute RIGHT
when the common path is confirmed clear before native loading.
The native cutter stage 2 RIGHT movement after a cut is preserved;
it now settles for 0.50 seconds before endpoint verification and the
ordinary rewind. The native LEFT stage 1 followed by stage 3 while LEFT
is deliberate, as shown by successful stock sequences. Do not switch
that cutting stage to RIGHT or omit it.

WHAT V4 DOES
- Preserves Creality's native cutting/retraction sequence, ACKs,
  original firmware limits and calibrated feed distances.
- After every successful native cut stage 2, waits 0.50 seconds then
  verifies RIGHT using consecutive fresh reads. Before native rewind,
  checks RIGHT again. A stable wrong endpoint may be corrected once
  per tool change (only when cutter and head sensors both clear,
  connected/not preloading, and the native move succeeds).
- Before load, uses native absolute RIGHT even when RIGHT was
  already electrically reported, if cutter and head sensors are
  clear. A qualifying endpoint recovery that has just commanded
  RIGHT is not followed by another redundant proactive command.
  Waits 0.50 seconds after the real home command, then checks the
  endpoint and both filament sensors again. The native request for
  a new RIGHT move is honored with the same qualified checks.
- Records native wheel values before and after return-to-cutter
  stage 1 and normal final MATERIAL retract; records the signed difference
  and native status. Missing/invalid readings are explicitly unknown.
  Does not add wheel queries while the path calibrator is running.
  R1 also skips extra wheel queries during native BUFFER polling;
  the original V4 measured every intermediate poll unnecessarily.
- At native unload completion, verifies RIGHT and both filament
  sensors clear, then verifies again before the next load.
- Intercepts the observed terminal stage-5 0x0c, or a stage-5
  exception, immediately; records position and filament sensors,
  latches and prevents further guarded native cut/feed/retract
  operations, rather than letting a retry close on a failed feed.
  Other native status values are not reinterpreted.
- Retains V3's qualified, empty-path-only handling of stage-3 0x1a.
  No re-cut or force-feed when a filament sensor is occupied.
- New status counters: positive_homes, native_right_returns,
  rewind_checks, load_failures. Latest records: last_return_to_cutter,
  last_pullback, last_load_failure. Existing console commands retained.

IMPORTANT LIMITS
Electrical RIGHT plus two sensor reads is not an independent
measurement of the physical blade gap. The added settle time is an
engineering trial, not a verified Creality firmware specification.
The measuring wheel is recorded as reported by the native driver; no
verified reference length for each slot, tolerance or wheel direction
sign has been established. V4 corrects qualified endpoint deviations
but does NOT auto-tune, force a pullback, guess a distance or treat a
wheel reading as proof of physical clearance. A latched fault pauses/
blocks further guarded motions, not an unconditional resume. It cannot
cancel movements already underway inside the CFS firmware.

UNCHANGED
Guppy U17, Fluidd, camera, mirror, Wi-Fi, Z offset, wipe/purge, tip
profiles, box.cfg, 35 mm cutter retraction and 6 mm DXC post-feed.
Only the reviewed marked guard block of the calibrator is replaced.
No firmware flash, service restart, or motion is done by the installer.

INSTALL
Cancel any paused print. Make sure the printer is idle, components
are cool before clearing filament and all covers are reassembled.
Never move the blade with trapped filament or work on energized
mechanisms. Once the common path is clear, in Fluidd:
    CFSC_CUTTER_STATUS
If required to restore the old guard's clear latch, use the native
guard's idle/empty-path-only manual control:
    CFSC_CUTTER_MOVE POSITION=RIGHT
Then check again:
    CFSC_CUTTER_STATUS
Expected position=1, cutter filament=0, head filament=False,
latch=clear. If it refuses, do not bypass it.

Extract the zip into /usr/data, then in PuTTY:
    cd /usr/data/K1Max-CFSC-Cutter-Guard-v4-r1
    sha256sum -c SHA256SUMS
    python3 install.py check
    python3 install.py install

After PASS, while still idle, do the full host service restart:
    python3 install.py check && /etc/appetc/init.d/CS55klipper_service restart
Wait for the printer and CFS-C startup checks to finish, then:
    python3 install.py status
    (Fluidd console) CFSC_CUTTER_STATUS
Expect running version 4, revision 1, no latch, RIGHT, both sensors clear.

TESTING
Use normal load/unload and a short supervised multicolor job with
the assembly closed. Then repeat the longer job under supervision.
Do not intentionally jam or repeatedly resume a latched failure.
Capture the diagnostic log:
    grep 'MADMAN CUTTER GUARD V4' /usr/data/printer_data/logs/klippy.log | tail -n 100
Or read current status over SSH:
    curl 'http://127.0.0.1:7125/printer/objects/query?cfsc_cutter_guard'
HOME / HOME VERIFIED = actual native RIGHT request and verification.
CUT RETURN VERIFIED = native RIGHT stage 2 settled.
REWIND = verified RIGHT before native retraction.
PULLBACK = fresh native wheel before/after.
PULLBACK VERIFIED = RIGHT plus two freshly clear filament sensors.
FIRST LOAD FAILURE = original failure captured before another cutting retry.
Per-slot log observations can later be compared to physically verified
good unloads; no learned distance is applied in this version.

ROLLBACK
With printer idle, path clear, guard latch clear, and RIGHT verified:
    cd /usr/data/K1Max-CFSC-Cutter-Guard-v4-r1
    python3 install.py restore
    python3 install.py check && /etc/appetc/init.d/CS55klipper_service restart
Backup retained at:
 /usr/data/GuppyScreen-CFS-C-Calibrator/cfsc_calibration.py.before-madman-cutter-v4
Installer checks exact native driver, shim and V3 addon fingerprints,
does not overwrite an unknown installation, and preserves owner/mode.
Do not bypass its idle/empty requirements. If any preflight fails,
keep the backup and report the exact message.

TEST STATUS
46 host-side simulated tests passed, including actual native home
invocation when RIGHT was already reported, dwell before rewind,
blocked rewind if RIGHT fails with filament present, wheel telemetry,
occupied-path holds, original stage-5 0x0c before native recovery,
V3's stage-3 handling, 20 consecutive simulated tool changes, and
exact V3 source replacement. No physical K1 Max test performed here.
This is a separate hardware-trial package, not an RC release.
