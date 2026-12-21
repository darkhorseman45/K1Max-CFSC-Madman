# RC2 — Madman Industries Barracuda
December 17, 2026

RC1 stays available as a historical rollback reference. RC2 is a new clean-setup package, not an in-place migration for Tony's already working printer.

| Change | Included implementation |
|---|---|
| U3 Z-offset | Dedicated Printer Tuning > Z Offset panel; macro pack paper-test save, show, apply and abort; pack-local persistent offset. |
| U4 Madman styling | Uniform CFS-C palette, contrast, borders and separation across main screen, all touch panels, controls and print status. |
| U5 logo | Original Barracuda artwork on Guppy and Fluidd; Engineering By Madman Industries credit. |
| U6 sleep | Never sentinel fix, live timeout selection, calibration protection, safe wake gestures. |
| Installer | Bounded-memory streaming SHA-256, binary copy, Fluidd ZIP CRC and extraction; original strict preflight and rollback preserved. |
| Quick Start | Factory-reset preparation and rationale, backup, root SSH, common reported password, passive start, remote key, stock checks, calibration and test print. |
| Orca | Tony's four-pass 85 mm prime sequence plus saved-Z macro; no slicer profile automatically replaced. |
| Source | Exact working U6 binary, matched complete source overlay and build script, historical U1/U2 source and prior update docs, licenses. Full ZIP includes base source archive; Core ZIP does not. |

RC1 native backend, Tip Lab, CFS-C colors/cutter/manual filament controls, dual-sensor acknowledgement, measured calibration, 99 macros, camera, remote pointer, alignment, passive/permanent startup and safeguards remain unchanged unless specifically noted. Native CFS-C timing, heaters, motion handlers and configs are not replaced by the screen update. No proprietary Creality code is included. The reported default SSH password is not stored in installation scripts. RC2 does not include a firmware flashing utility; permanent startup still requires a validated offline recovery/write method.
