# Path Calibration and Tip Forming Lab

[Wiki Home](Home.md)

## Path Calibration

![Path Calibration](../source/barracuda-u17/previews/21-cfs-calibration.png)

Select the physical extruder (DXC or Creality), occupied slots and appropriate material/temperature. Run the supervised native load/unload trials with a clear nozzle discharge area; do not print while calibrating. The measuring wheel provides transport-distance evidence, the cutter switch identifies arrival/clearance near the buffer, and the head switch confirms arrival at the extruder. Review measured feed/unload distances, estimated tubing path and candidate post-switch feed. A wheel-derived estimate is not a direct tape-measure length.

Successful calibration applies and saves the profile automatically; the addon backs up box.cfg, updates supported shared settings and applies per-slot post-switch feed through the reviewed native loader. The per-slot figure is NOT the same as a shared box.cfg feed field. Where post-switch evidence is unavailable the result preserves the known baseline rather than inventing a new value. Follow the prompt to restart Klipper while idle if necessary, and test every slot again. Restore original settings returns the saved backup. Hardware geometry, material and wheel slip affect results; do not reuse Tony's 6 mm or 37 mm measurements universally. See [calibrator technical notes](../docs/GuppyScreen-CFS-C-Calibrator.txt).

## Tip Forming Lab

![Tip Lab](../source/barracuda-u17/previews/22-tip-lab.png)

Choose a test slot and the corresponding material profile. The dropdown browses profiles independently of slot assignment. For a non-RFID occupied slot, Set Slot Type updates the native material metadata. Inspect the live profile: signed extrude/retract distances, feed rates, pauses and temperature offsets affect tip formation. Apply drafts to the live profile before testing; Reload discards unsaved changes, Undo returns an edit to its earlier state.

Adjust the test-only **Extrude NN mm** tile (20–100 mm, default 60 mm; plus/minus 5 mm). This is additional filament after initial native load. It lasts for the current GUI session, not box.cfg. Park above a clear discharge area. Run Tip Test: native load, verified extra extrusion, native unload, then nozzle target off. Inspect the actual tip; the software cannot judge shape. After a successful test of the same revision, Save Profile persists that material alone. Save All + Cool persists the entire live catalog. Both create a backup before writing and verify nozzle target zero. Cool Nozzle is available separately. If cooldown confirmation is lost, check the actual target directly.

Never use Tip Lab during printing or paused-print recovery. Save/restore the tip JSON only through supported commands, and retest after changes. [Original U14 lab details](../docs/Barracuda-U14-historical.txt).
