# Sick Fish Barracuda RC5.7.12 — USB R20

## Read this before installing: configure your own printer

This is an **actively maintained project**, with changes, improvements and updates planned. Please open a [GitHub issue](https://github.com/darkhorseman45/K1Max-CFSC-Madman/issues/new) if you encounter a problem. Include the release and Update Center version, motherboard, extruder/hotend, filament type, relevant Klipper log and reproduction steps. Please remove passwords, access codes and other private information from logs. We welcome reproducible reports so we can investigate and fix problems.

The tested platform is a **2023 Creality K1 Max, motherboard CR4CU220812S11**, with CFS-C and DXC extruder, on reviewed firmware K1MAX_V1.1.0.27.20260703. The USB image filename is a packaging identifier, not a different validated motherboard revision. Other hardware is not certified by these results.

**Do not copy the test printer's personal settings.** Complete the first-time setup wizard, calibrate the individual CFS-C paths, set your own Z offset and verify your wipe/purge geometry and mesh settings. The included tip-forming profiles are starting points, not guaranteed formulas for every machine, brand, material or temperature. Use the Tip Forming Lab to adjust and test each material. Aim for a clean, narrow, pointed tip with very little or no stringing, a reliable DXC release and unobstructed return through the CFS-C cutter. Save your successful profiles; verify them in a supervised multicolor print. The same active profiles are used in the shared filament routines. Do not force filament through a jam, bypass cutter/sensor checks or assume software can correct a physical obstruction.

## R20 changes from R19

- Integrates the exact owner-tested Filament Parity R1 and DXC Release R1/R2/R3 backend. The shared native loading and unloading path uses saved Tip Lab profiles for calibration, manual operations and production color changes as applicable. DXC-first tip execution and native return are coordinated: native CFS-C return may take over after the tip sequence completes even while the head switch is still occupied, and the switch must clear before cutting. Failure handling retains the feeder-stop and cutter safety checks; it does not treat an unconfirmed stop as safe.
- Preserves the previous calibration recovery patch, dry second cutter cycle, 40 mm cut length, Tip Lab save permissions, end-of-print cleanup (clears the active virtual SD file/status without deleting the G-code), startup/homing, adaptive mesh and purge, saved wipe, direct Z-offset, touchscreen, Fluidd and prior fixes.
- Fresh provisioning includes the following two owner-selected trial baselines. The remaining material catalog is unchanged. Each row is **move mm / feed mm/min / dwell sec / temperature offset °C** relative to the unload base temperature:

| Profile | Step | Move | Feed | Dwell | Temp offset |
|---|---:|---:|---:|---:|---:|
| Generic PLA | 1 | -40 | 480 | 0 | 0 |
| | 2 | +1 | 225 | 2 | 0 |
| | 3 | -40 | 480 | 0 | -12 |
| Generic PLA-Silk | 1 | -40 | 480 | 0 | -14 |
| | 2 | +1 | 225 | 2 | 0 |
| | 3 | -40 | 480 | 0 | -22 |

At a 220 °C unload base the silk steps target 206 °C and 198 °C; PLA targets 220 °C and 208 °C. Tune for your actual filament and hotend. **Existing saved profiles are not replaced by the updater.** If you want these starting formulas, enter and test them in Tip Forming Lab yourself.

## Updating an existing installation

On an idle, unloaded printer with both heater targets off, open the Update Center and check for updates. R19/U35 installations install U36 first (compatibility worker only; the screen binary is unchanged), then check again and install U37. U37 replaces only the verified shared filament backend and updater; if the exact R3 backend is already installed it does not request another Klipper restart. Otherwise it restarts Klipper once. Save or discard unsaved Tip Lab changes and reload the JSON if an external profile edit is detected. Do not update during an active or paused print.

Older supported, unmodified versions follow their existing incremental update sequence through U35 first. The update refuses unknown backend revisions; do not force it. All existing profiles and configuration (including Z offset, calibration lengths, mesh and wipe/purge) are retained. Fresh USB/manual R20 packages include U37 directly. The separately supplied optional profile installer is an explicit catalog reset, not an in-place update; do not run it to upgrade a configured printer.

## Validation and hardware notes

The owner tested the exact shared R3 backend in all four Tip Lab slots and in multicolor print operations. After tuning the material formulas, the owner observed clean pointed tips, greatly reduced strands and reliable changes. Intermittent feed/return and cutter-path faults were observed during the longer tests; a reseated spool and trimmed tip resolved an incoming feed fault. The owner also observed shavings near the original Creality cutter opening. Mechanical wear, misalignment or an obstruction can still interrupt a print; these observations are not proof of a universally defective part. No universal error-free print guarantee is made.

The combined R20 USB image and panel delivery are validated offline by the build; a fresh R20 flash and the U36/U37 delivery sequence have not yet been tested on physical hardware. Prior release assets remain available for recovery.
