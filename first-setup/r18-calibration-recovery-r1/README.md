# R18 maintenance: DXC Calibration Recovery R1

For the reviewed R18 / U33 calibrator on the owner's 2023 K1 Max CR4CU220812S11 with CFS-C and DXC.

After slot A reached the DXC switch, the switch subsequently cleared, the native 3 mm forward command was rejected, and the old recovery attempted an unsupported mode change (FS2840). This narrowly scoped patch sends the existing native feeder-stop command when the post-switch forward command fails, then propagates the failure instead of attempting another feed. It does not claim to fix the original loss of switch detection.

The owner installed the exact source change, completed a full printer/CFS-C power cycle after persistent FS2840 rejection, and successfully calibrated slot A at 3 mm, measuring 110.26 mm pull. A follow-up multicolor print is underway. The failure-stop behavior was tested offline; a successful calibration does not prove the physical stop-on-failure branch.

All saved calibration values, tip profiles, cut length, mesh, purge/wipe, Z offset, other slots' settings and normal print handoff code are unchanged.

## Install (R18/U33 only)

Download [Alliance-CFS-Calibration-Recovery-R1.py](Alliance-CFS-Calibration-Recovery-R1.py), upload it to `/usr/data` on the printer using your usual file transfer method. With the printer idle, unloaded, feeder stopped and heaters off, run:

```sh
python3 -B /usr/data/Alliance-CFS-Calibration-Recovery-R1.py && /etc/appetc/init.d/CS55klipper_service restart
```

If already installed, the installer exits without changing anything or requesting a restart. The expected source SHA-256 is pinned, the original file is backed up, and source ownership/mode are preserved.

- Before: `491c8cedcc7b1c2f3d8a16706b4cd10c996b8b9b78f8ed8a0b1c5d19c06a8635`
- After: `6695b603d1b983649ccb127da601eb2acb436d9aae575d3bd22c04c986e4e0a2`

This is a standalone maintenance fix, applied after U33 or fresh R18. The original published USB R18 image and U32/U33 panel assets remain unchanged.
