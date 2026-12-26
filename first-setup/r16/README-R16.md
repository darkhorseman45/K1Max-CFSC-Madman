# Sick Fish Barracuda RC5.7.8 — USB R16
**Owner-tested wipe/purge and homing fixes. Fresh-stock combined USB image is an offline-verified setup beta, not a new physical flash validation.**

**Hardware compatibility:** Developed and physically tested on the owner’s **2023 Creality K1 Max, motherboard `CR4CU220812S11`**, with native CFS-C and DXC. The `CR4CU220812S12` identifier in the USB OTA filename identifies the reviewed firmware image/base, not a physically tested S12 motherboard. Other motherboard revisions and production years have not been validated. Verify your physical motherboard and the exact reviewed stock firmware before installation.

This release carries forward R15 with only the following approved changes:

- Exact owner-tested screen, including wizard mascot, busy indicator, touch setup, guided wipe save and 20/50 mm XY jogs, absolute positioning, selectable adaptive purge, and reconnect-safe guided homing completion. A completed home is verified by a command-specific token without resending motion.
- Saved-coordinate native nozzle cleaning. The wipe must be configured on each printer before printing. With no saved profile, native nozzle cleaning stops with an explicit message rather than silently using stock coordinates. The owner must verify pad clearance and teach both endpoints under supervision.
- The existing adaptive purge setting translates the saved line geometry and retains its extrusion amount, lengths, pass count and speed. It is OFF until selected in Wipe & Purge. The supplied Orca start G-code passes first-layer bounds; reslice after updating.
- The existing, separately owner-tested cutter recovery R2 changes are included exactly, with 35 mm cut length, 208 C tip-forming target, native feed state and previous 3 mm starting calibration / 120 mm F450 extrusion behavior retained.
- No changes to the R15 update-center worker, camera, Fluidd, networking, offset defaults, native motion limits, kernel/RTOS, power recovery, or other settings. Private saved profiles, access codes and IP addresses are not distributed.

## New installations
Use the USB image only on the matching reviewed 2023 K1 Max S11 test hardware with the July 3, 2026 S12 native firmware base. Check the SHA-256 associated with this release, not a prior image with the same native filename. The USB builder ZIP is also supplied. Existing installations are preserved by first-boot; do not use a fresh install to overwrite an already working printer.

Follow the first setup wizard and save your own wipe and purge profiles. Configure the offset on your own machine. For adaptive placement, copy the provided Orca machine start G-code and enable the Adaptive option after confirming the purge path and first-layer bounds. Do not use an older stock L prime-line snippet.

The exact owner-tested screen SHA-256 is `3e27ec0e6f6987f69660646e1ad5a55f50b4b5008393dc1ee2980f65044cb638`. The builder reconstructs it byte-for-byte from the published R15 display and a verified delta. Source overlays are included for audit and reproduction. The build report records every changed embedded file. USB rebuild checks compare every native filesystem member and the kernel/RTOS bytes to the prior published image.

**Verification scope:** The owner reported that guided setup, wiping in the saved location, purge in front of the print, and homing worked on his existing printer. The consolidated fresh USB installer is tested offline; a complete long multicolor print and clean-stock physical provisioning are not being claimed as newly verified. The older release remains available.

## Major changes during December 19–25, 2026

This is a cumulative summary of the week's work, not a list of new runtime changes introduced by R16. Earlier releases and their individual validation limits remain available.

| Area | Major changes |
| --- | --- |
| Installation and boot | Consolidated native-fingerprint-checked USB/manual installation, first-boot setup, persistent Sick Fish/Fluidd startup, corrected Python stdin at native boot, low-memory watermark tuning, and rollback/backup tooling. |
| Sick Fish Barracuda | Branded touchscreen, live print preview and English console, setup wizard with touch calibration first, wizard navigation, access-code display, animated busy indicator, and independent X/Y frequency checks. Guided nozzle-wiper teaching, save-crash correction, 20/50 mm XY jogs, and reconnect-safe homing completion are included. |
| Fluidd and updates | Authenticated live screen/mouse mirror, click/drag compatibility fix, on-demand camera, direct Update Center download/verification/backup/restart, and U28 private update-directory ownership correction. Encrypted System Backup and authenticated Fluidd export were added earlier this week. |
| Networking | Existing Wi-Fi/static-IP management retained; owner verified a saved static configuration. No personal IP address, Wi-Fi credential, or access key is included. |
| CFS-C and DXC calibration | Per-slot incremental loading beginning at 3 mm, 1 mm recoverable retries, gentle gear engagement, 120 mm extrusion at F450, automatic feeding disabled during calibration, and per-slot recording. Observed approach-speed instrumentation informed the handoff; measured unloaded spool-specific values are not preloaded. |
| Print color changes | Calibrated DXC gear assist, smooth handoff with native buffer control, failed-feed stop handling, simplified unload sequence and the cutter recovery R2 behavior. The cut length is now 35 mm. Material is not to be intentionally fed against a closed cutter; recovery retains native switch/readback checks. |
| Tip forming | Simplified Generic PLA and PLA-Silk movements, consolidated withdrawal, 208 C print-unload target, F480 final withdrawal, and Tip Lab movement-entry range up to +/-40 mm. Other retained material catalog entries are unchanged. |
| Start-of-print motion | Saved Z-offset support, elimination of the stock L-shaped prime line, native wipe redirected to the saved wipe profile, corrected absolute XY jog behavior, and optional adaptive purge in front of the model using the saved purge length, extrusion volume, passes and speed. The Orca start example is supplied. |
| Recovery | Optional native power-loss recovery Z-checkpoint work was retained from earlier releases. The owner's later recovery produced an incorrect physical Z height: that issue is **not fixed or newly validated** in R16. |

The owner has verified the latest guided wipe, saved wipe location, front-of-model purge and correct homing on his running printer. Successful earlier color changes and screen/update operations are separate observations, not certification that all long prints or fresh USB installations will complete without error.
