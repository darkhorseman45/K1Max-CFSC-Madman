ALLIANCE ELECTRONICS
K1 MAX CFS-C CUTTER SIMPLE V5
Upgrade from the exact V4-R1 installation.

PURPOSE
Remove the extra positive homing, recovery movements, multiple
endpoint reads, frame delays and wheel queries added by earlier guards.
The native Creality cut and feed sequence is retained. LEFT=2, RIGHT=1
are the endpoint values verified on the user's printer. Native stage 1
moves LEFT and stage 2 returns RIGHT. No new actuation or substitute
success response is inserted.

A single endpoint read follows each native cutter move. A single
endpoint read precedes the first feed and rewind boundaries, not each
repeated internal feed/BUFFER poll. The native stage-3 cut feed is left
in its original position in the sequence. On a native cutter failure,
endpoint mismatch, or observed terminal stage-5 status 0x0c, stop
without an extra cut, re-feed or synthetic acknowledgement. This avoids
a repeated cut into a partially loaded path. No other settings change.

INSTALL
Cancel/finish any paused print and clear the filament path. Confirm
the hardware is connected and both the cutter and head sensors are
clear. Use CFSC_CUTTER_STATUS from Fluidd. RIGHT=1 is the feed-through
position confirmed on this printer.
If the cutter is not at RIGHT and the path is confirmed empty, the
existing CFSC_CUTTER_MOVE POSITION=RIGHT can be used at idle.
Extract this directory under /usr/data and run:
    cd /usr/data/K1Max-CFSC-Cutter-Simple-v5
    sha256sum -c SHA256SUMS
    python3 install.py install
    /etc/appetc/init.d/CS55klipper_service restart
After Klipper and the native CFS-C checks finish, verify:
    python3 install.py status
    curl 'http://127.0.0.1:7125/printer/objects/query?cfsc_cutter_guard'
Expected version: 5, revision: 0. The installer changes only the
calibrator's appended guard. Exact old source is backed up to:
    /usr/data/GuppyScreen-CFS-C-Calibrator/cfsc_calibration.py.before-alliance-cutter-v5
To restore V4-R1 while idle and clear:
    python3 install.py restore
    /etc/appetc/init.d/CS55klipper_service restart

TEST RESULTS
10 mocked unit tests passed. Replayed the user's 81-color-change
G-code sequence with mock native operations and nominal immediate
physical actuation: all 81 transitions and final unload passed.
Zero extra absolute homes and zero additional measuring-wheel queries.
Injected terminal stage-5 failures at each of the 40 transitions to
logical T0: all stopped at RIGHT, without initiating another cut.
The model does not emulate the real firmware or physical transport.
If a position switch asserts before the blade physically clears, this
simple version does not add a settling interval; the delay-sensitivity
model did not pass with a nonzero simulated clearance lag. No bench
test has been performed. The underlying native stage-5 failure may
still occur; this version is a simplification, not proof of repair.
