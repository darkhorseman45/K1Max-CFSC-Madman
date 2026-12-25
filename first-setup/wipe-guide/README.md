# Guided wipe-pad teaching — source candidate

Based on the retained first-setup C++ sources in the R15 repository (R11
source snapshot), with only the wipe-setup integration changed. **Not an
installable release or firmware image.** The exact R12/R14/R15 screen was
preserved as a binary and its complete matching source snapshot was not retained
(see README-R12.md). Do not replace the released screen with a rebuild from
this older source, or claim that all newer screen features are retained.
The changes must be ported to the complete verified current screen source and
tested on the physical printer before a new USB/updater release.

## User flow

- First Setup, after Z Offset: Wipe & Purge → Set up wipe pad.
- With the plate empty and pad removed, tap Home printer. Native homing
  finishes first; the guide raises the nozzle to a 35 mm working clearance.
  The previously saved Z offset, if any, is applied through the existing
  macro; no saved offset is changed. Wait for the bed and nozzle to be cool.
- Attach the pad. Use X/Y jog buttons at clearance, then Z buttons (1 or
  0.1 mm) to position the nozzle at the left contact point.
- Save LEFT. Jog horizontally to the right end of the straight pad at
  the same Y and Z and save RIGHT. The guide then lifts to clearance.
- Enter number of wipes and speed in mm/s. Save uses the existing
  KMAX_WIPE_SAVE macro and compares its saved-variable readback with the
  taught values. Back/cancel does not replace the saved profile.
- Users who do not have a wipe pad can skip this wizard step.
- The existing Wipe & Purge panel has a Guided wipe button to repeat the
  procedure later. The original manual editor, purge profile, save macro,
  and runtime wipe direction (right-to-left) are preserved.

This teaches a straight X-axis wipe path in the existing macro range:
contact Z 0.05–30 mm, stroke 1–150 mm, 1–20 wipes, 1–200 mm/s, clearance
35 mm. Geometry probes are deliberate, supervised, bounded jogs at fixed
slow speed; there is no automatic purge/extrusion or physical wipe test on
save. There is no change to the user's slicer start macro; using the saved
profile requires the existing KMAX_START_WIPE call.

## Offline verification

All three modified translation units (setup_wizard.cpp, wipe_purge_panel.cpp,
wipe_guide.cpp) compile to MIPS32r2 objects with the original GCC 7.2 toolchain.
The host model test verifies live-limit checks, cold/idle/paused and homed
conditions, offset matching, left-to-right capture at constant Y/Z, and the
exact existing wipe save command. No printer was contacted and no full
screen build, USB rebuild, or real motion test has been performed.

To review the candidate in a scratch copy of the retained source tree,
overlay `source-overlay/` and compile with its usual toolchain. Do not
distribute that older-source rebuild as a replacement for R15.
