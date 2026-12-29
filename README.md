# Alliance Electronics • Sick Fish Barracuda

## Hardware compatibility — 2023 K1 Max test platform

This entire project is based on the owner's **2023 Creality K1 Max (S11 test system)**, using its owner-confirmed physical motherboard **`CR4CU220812S11`**, with the CFS-C system and DXC extruder. All physical testing and hardware compatibility statements refer to that test platform and its reviewed firmware configurations. Other production years, motherboard revisions or replacement boards, and other K1-series models have not been validated by this project. Do not assume compatibility from the K1 Max model name alone; verify your motherboard and the release-specific firmware requirements before installing.

| Hardware / firmware | Compatibility status |
|---|---|
| Physical motherboard `CR4CU220812S11` (2023 K1 Max, native CFS-C, DXC) | Owner-tested platform; release-specific validation applies. |
| Physical motherboard `CR4CU220812S12` and other board revisions | Not physically validated by this project. |
| Firmware base `K1MAX_V1.1.0.27.20260703` | Reviewed native CFS-C base on the owner's S11 printer. |

**Important:** The released USB image names retain the native OTA prefix `CR4CU220812S12`. This is the firmware package identifier, not the physical motherboard revision. The older documentation incorrectly identified the owner's PCB as S12. The physical S11 PCB marking is authoritative; do not rename the published image or infer S12-board support from its filename. See [USB installation and compatibility](wiki/USB-Installation.md#1-read-before-starting).

## Why this project exists

Sick Fish Barracuda is a ground-up integrated system built specifically around the reviewed K1 Max/CFS-C platform — not a loose set of cosmetic tweaks or unrelated macros. The project combines a purpose-designed touchscreen workflow, native CFS-C and DXC integration, measured calibration, boot provisioning, Fluidd mirror and camera integration, configuration tooling, update delivery, backup and recovery documentation, and a reproducible USB/manual installation pipeline. It deliberately retains Creality's native controller, firmware kernel/RTOS and supported hardware interfaces, as well as upstream GuppyScreen and Fluidd foundations. Those components have not been rewritten from scratch.

The work reflects weeks of iterative hardware testing, failure diagnosis, calibration logs, compatibility checks, exact-baseline updates, and revision-by-revision improvements. Physical results are reported separately from offline validation; a new combined release is not automatically certified by a successful test of one component. The goal is a coherent, maintainable platform that other owners can install and configure for their own machines without copying the test printer's private settings.

## Please read: configure your own machine

**This is an actively maintained GitHub project.** We will continue making changes and improvements as testing and owner reports identify opportunities. If you encounter a problem, please [open a GitHub issue](https://github.com/darkhorseman45/K1Max-CFSC-Madman/issues/new) so we can investigate and fix it. Include your release/Update Center version, motherboard, extruder and hotend, material, relevant Klipper logs and steps to reproduce. Remove private access codes and credentials before posting.

**Every installation must be configured for its own printer.** Complete the setup wizard and calibrate your CFS-C filament paths, Z offset, wipe/purge geometry and bed mesh on your own machine. The included tip-forming formulas are **starting points**, not universal settings. We strongly encourage owners to use Tip Forming Lab, adjust each material and save the results. Aim for a clean, narrow, pointed tip with very little or no stringing, proper DXC release and smooth return through the cutter. Verify your settings in a supervised multicolor print. Do not force a jam or bypass protective sensor and cutter checks.

## RC5.7.12 — Sick Fish Barracuda / USB R20 (December 28, 2026)

[**Latest R20 release and downloads**](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/RC5.7.12-setup-beta) · [Ready-to-install USB image](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.7.12-setup-beta/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261224.img) · [USB image SHA-256](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.7.12-setup-beta/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261224.img.sha256) · [R20 source and build files](https://github.com/darkhorseman45/K1Max-CFSC-Madman/tree/d6cf8e01c533129cdae909e2c2bf04e6d24e3594/first-setup/r20)

R20 consolidates the exact shared Filament Parity and DXC Release R3 routines, while retaining the R19 calibration recovery, previously approved cutter, save permissions, end-of-print, homing, bed mesh, wipe/purge, Z-offset and screen fixes. The two fresh-install Generic PLA and PLA-Silk formulas are starting points, not universal recipes. Existing saved values are preserved. All four slots passed the owner's Tip Lab tests, and the owner tested the backend with multicolor printing; occasional feed/return and cutter path faults were still observed. See the release notes for the exact recipe, setup instructions and validation scope.

**Existing R19/U35 installations:** when idle, unloaded and heaters off, install U36 (compatibility bridge) first, then check again to install U37 (shared filament backend). The exact already-installed backend does not require another Klipper restart; otherwise U37 restarts Klipper once. Existing custom profiles and settings are retained, and unknown revisions are rejected. Fresh R20 USB/manual installations include U37. Earlier supported, unmodified versions follow the existing incremental route through U35 first.

The combined USB image and both update archives passed offline verification, including unchanged native kernel/RTOS payloads, unchanged screen binary and profile-preservation checks. The complete R20 fresh flash and U36/U37 delivery have not been tested on physical hardware. The reviewed test machine is the 2023 K1 Max with CR4CU220812S11 motherboard and CFS-C/DXC, using K1MAX_V1.1.0.27.20260703. Prior releases remain available for recovery.

## RC5.7.11 — Sick Fish Barracuda / USB R19 (December 27, 2026)

[R19 release and downloads](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/RC5.7.11-setup-beta) · [R19 source and build files](https://github.com/darkhorseman45/K1Max-CFSC-Madman/tree/rc5711-r19-calibration-recovery/first-setup/r19)

R19 integrates only DXC Calibration Recovery R1. When the post-switch forward feed command fails, the calibrator sends the existing native feeder-stop command and aborts the failed handoff instead of attempting another feed. All successful calibration behavior, normal print color changes, saved profiles and R18 functionality are unchanged. The owner successfully recalibrated slot A at 3 mm after applying the patch and fully power-cycling the printer/CFS-C; the stop-on-failure path has been checked offline.

**Existing R18/U33 installations:** while idle, unloaded and with heaters off, install [U34](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/U34), then check again and install [U35](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/U35). No saved configuration is rewritten. U35 restarts Klipper only if the calibrator needs updating. Fresh USB R19 installations include U35 directly. The combined USB and new panel transport passed offline validation and have not yet been installed on physical hardware.

## RC5.7.10 — Sick Fish Barracuda / USB R18 (December 27, 2026)

[R18 release and downloads](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/RC5.7.10-setup-beta) · [R18 source and build files](https://github.com/darkhorseman45/K1Max-CFSC-Madman/tree/rc5710-r18-tested-rollup/first-setup/r18)

R18 includes the owner's tested three-step Generic PLA-Silk formula, Tip Lab-controlled print profiles, the approved native Silk pullback retry and second dry cutter cycle, successful EOF active-file/status clearing without deleting G-code, and permanent Tip Lab save ownership correction. All R17 motion, screen, cutter length, macro, mesh and configuration behavior outside these requested changes is retained. Existing custom Tip Lab profiles are preserved by the panel update.

**Existing R17/U31 installations:** while idle, unloaded and with heaters off, open Update Center, check updates and install [U32](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/U32), the worker-only bridge. Once the screen returns, check updates again and install [U33](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/U33), the R18 backend. Klipper restarts once if required. The panel update is restricted to the reviewed baseline; a fresh R18 USB install includes U33 directly.

The owner tested the backend and formula on his 2023 S11 machine. The complete USB build and panel transaction passed offline validation; the new combined image and panel delivery route have not yet been physically tested.

**R18 maintenance fix:** [DXC Calibration Recovery R1](first-setup/r18-calibration-recovery-r1/README.md) — stop the feeder after a rejected post-switch calibration handoff, without changing saved profiles or normal color changes.

## RC5.7.9 — Sick Fish Barracuda / USB R17 (December 26, 2026)

[R17 release and downloads](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/RC5.7.9-setup-beta) · [R17 source and build files](https://github.com/darkhorseman45/K1Max-CFSC-Madman/tree/rc579-r17-tested-rollup/first-setup/r17)

R17 consolidates the approved startup/homing, native bed mesh, touchscreen resume and initialization, end-of-print, direct Z-offset, 40 mm cut length, and Generic PLA tip-forming revisions. The fresh USB image and manual installation ZIP passed reproducible offline build validation for the reviewed 2023 S11 test platform; the combined USB image has not yet been physically flashed, and the latest Generic PLA tail adjustment is still undergoing print validation. Existing installations with these patches already applied do not need to reinstall. Automatic in-place migration to R17 through Update Center is not included in this release.

## RC5.5 — Sick Fish Barracuda / USB R6 (December 23, 2026)

[RC5.5 downloads](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/RC5.5) · [RC5.5 instructions](wiki/RC5.5.md)

The verified RC5.5 software ZIP and USB R6 builder contain exactly the approved Native Handoff R1 (4 mm conditional stage 7), Live Preview R1 (bright completed layers, shaded remaining layers; progress bar retained), and unchanged U26 updater. The owner completed a long multicolor print with Native Handoff R1, built and installed the R6 image, confirmed automatic archival and Barracuda startup, checked both installed component hashes, restored the exact U26 worker on his existing installation, and confirmed Update Center worked. Physical layer-shading behavior for a complete new print and clean-stock first-boot provisioning remain separate validation items.

**[Download the exact owner-tested ready-to-install R6 USB image](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.5/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img)** · [SHA-256](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.5/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img.sha256). No builder required. The image and both ZIP archives are published without rebuilding or changing their bytes. RC5.4 remains available as a historical rollback release; the prior instructions below are historical, not requirements to reinstall.

No changes to firmware kernel, memory tuning, swap/ZRAM, printer configuration, CFS cutter double-cycle, camera, Fluidd, or other components. Existing installations are preserved by USB first boot; fresh installations stage U26 directly without a bootstrap.

**Serious Engineering. Questionable Mascots.**

## K1 Max + CFS-C public release candidate 5.4 (RC5.4)
<img src="docs/assets/alliance-home.png" width="800" alt="Alliance Electronics Barracuda home screen showing mascot artwork and categorized sidebar">

A single, checksum-verified distribution of the Sick Fish Barracuda U26 touchscreen, native CFS-C extensions, all configuration panels, Fluidd integration, on-demand camera, profiles, update tooling, original art and source code.

**Tested and verified by the owner on his own 2023 Creality K1 Max S11 with CFS-C and DXC.** All final print tests completed without Klipper errors following the memory adjustment; a cutter issue remains the exception, addressed by the included native double-cut change. This public release candidate is not vendor firmware or a guarantee for other machines. Do not install or update during a print.

**USE AT YOUR OWN RISK.** Alliance Electronics is not responsible for bricked, destroyed, mutilated or damaged hardware or lost data, to the extent permitted by applicable law. Read the [full disclaimer](DISCLAIMER.md) and [validation record](VALIDATION.md).

- [RC5.3 System Backup (U23)](wiki/System-Backup.md) — verified USB backup and encrypted Fluidd export
- [RC5.2 direct touchscreen installation](wiki/Update-Center.md) — physically validated U22
- [RC5.1 purge-position correction](addons/purge-position/README.md) — verified startup/material-change position fix
- [Quick start](QUICK-START.md) — installation and initial setup
- [Recommended hardware & upgrades](wiki/Recommended-Hardware.md) — owner-recommended parts and Amazon links
- [User wiki](wiki/Home.md) — instructions for each panel, troubleshooting and recovery
- [Choose your installation mode](wiki/Installation-Modes.md)
- [Passive root installation](wiki/Passive-Root-Installation.md) — includes the Windows SSH launcher
- [Permanent root installation](wiki/Permanent-Root-Installation.md) — includes the Windows/WSL boot-hook builder
- [Updates and release process](wiki/Update-Center.md)
- [Technical manual](TECHNICAL_MANUAL.md) — implementation, file map, architecture
- [Memory fix and native double cut](wiki/Memory-and-Cutter.md)
- [Validation status](VALIDATION.md)

## RC5.4 — Sick Fish Barracuda U26 and firmware-style USB R5

**U26 is owner-tested and integrated into fresh installation packages.** The original R5 native USB flow was physically verified; the U26 image rebuild is separately checked offline. Existing U26 users do not need to reinstall.

**Old hardware never dies. The Madman just modifies it. STOCK SUCKS!**

- **[Download the ready-to-install R5 USB image](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.4/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img)** · [SHA-256 checksum](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.4/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img.sha256) · [Full RC5.4 release](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/latest). No PC builder required.
- [Complete USB installation instructions](wiki/USB-Installation.md): reviewed July CFS-C firmware base on the physical S11 test board only; copy the verified ready-made image to a FAT32 USB stick, then use the native touchscreen. The optional builder remains available.
- [U25 branding-only migration](wiki/Sick-Fish-Barracuda-U25.md) for an existing reviewed U23/U24 installation; no firmware flash required.
- The owner verified R5 native update, automatic image archival, automatic Sick Fish startup, startup artwork, and no repeat prompt after removing an unrelated old .img. Fresh-stock automatic provisioning has offline tests but still requires physical clean-stock validation.
- Retains all earlier panels, encrypted System Backup, Update Center, native CFS-C, print configuration, calibration, and passive/permanent startup choices. The July stock stage-7 feed remains native 2 mm until the owner calibrates it. No owner's Z offset or purge profile is imposed.
- Existing RC5.3 and earlier releases remain available. The manual software ZIP and exact USB kit are separate assets; the USB kit includes the full software stack.

## RC5.3 System Backup — December 22, 2026
The owner verified the U23 panel on his printer, created a second encrypted USB backup with zero live-capture warnings, and confirmed the encrypted Fluidd export. Fresh RC5.3 stages U23. Existing exact U22 installations use the bundled one-time `sh install.sh backup-install` migration; the online U22 updater cannot add the extra helper files. No print or firmware configuration changes. No physical restore has been tested. See [System Backup](wiki/System-Backup.md).

## RC5.2 direct update — December 22, 2026
The owner confirmed U22 installed directly from Guppy and its display/mirror restarted and reconnected successfully. Fresh RC5.2 installs include the exact U22 English-preview binary, checked worker, and root-owned private update directory. Existing exact U22 users need no reinstall or config change. Other reviewed English-preview baselines can use the one-time local updater migration. See [Update Center](wiki/Update-Center.md).

## RC5.1 positioning update — December 22, 2026
The owner confirmed successful startup, DXC loading and multicolor changes after aligning the native startup and CFS purge park with the saved prime-line start (X15 Y5 on his printer). Existing RC5/U17 users need only the new config helper, not a reinstall. The helper reads your own saved profile; it never changes cutter, feed, retract, homing, Z or display settings. Use it explicitly after previewing your saved purge geometry. See [instructions](addons/purge-position/README.md).

## Installation in brief
**A working customized printer does not require a factory reset.** Keep your existing validated startup configuration, per-slot profiles, saved offset, spool information and networking. Finish the current print before making changes.
1. Extract the RC5.4 archive (the extracted folder retains the RC5 name for compatibility) on your PC; transfer the directory to /usr/data.
2. New clean stock install: follow the quick start and audit, check, install, activate, extras and optional Wi-Fi sequence. Root access is a prerequisite. Obtain upstream Fluidd separately. Choose passive or permanent mode.
3. Existing U14–U16: use `sh install.sh upgrade-check` and `sh install.sh upgrade` while idle. This is a legacy upgrade path; follow the English-preview migration in the Update Center wiki afterward. For a matching legacy Fluidd installation only, `sh install.sh companions` applies the header fix and stages the camera update, with separate backups.
4. Fresh installs include a single pre-feed endpoint check and double cut; the July stock USB-compatible baseline retains its native 2 mm stage-7 setting until calibrated. Legacy 4 mm override instructions apply only to the reviewed earlier profiles. Old guards are historical only. Existing installations follow the separate exact-baseline updates in QUICK-START.md.
5. For compatible future UI releases, use **System > Update Center > Check updates > Install update**. Fresh RC5.4 manual and USB installations include U26 automatically; no bootstrap is needed. Only installations made with the earlier U25 package require the [one-time RC5.4 compatibility fix](wiki/Update-Center.md#rc54--u25--one-time-update-center-compatibility-fix-u26). The U26 worker recognizes RC releases, verifies, backs up, installs compatible U-series updates, and restarts the display/mirror directly. No background firmware update; RC5.4 remains the latest full installer.

## Feature map
- Home: live temperatures, graphs, print/file status, homing, extrusion, light, fan/actions.
- Filament: Change Filament, Spool Setup, Colors/Cutter, Manual Extrude, Path Calibration, Tip Forming Lab, Dryer Monitor, Wipe & Purge, Spoolman.
- Tune: Z Offset, Bed Mesh, Fine Tune, Homing, Input Shaper, Belts/Shake, Limits, TMC Autotune and Metrics.
- Macros and Console: categorized commands, direct console and readbacks.
- System: Wi-Fi/IP, printer selection, Touch & Mouse, System Info, Update Center, System Backup, Power Devices, service restarts.
- Fluidd: authenticated Guppy mirror in the header beside the printer name; remembers control authorization locally; shared live on-demand camera.
- Optional tools: Windows passive SSH startup, persistent SquashFS hook builder, test suites, slicer profiles and historical release notes.

## Repository layout
`payload/` ready runtime assets; `runtime/` boot/update control; `addons/` optional exact-baseline components; `optional/` macros and auxiliary tooling; `source/` upstream source archive, custom source overlays and artwork; `profiles/` slicer examples; `tests/` offline tests; `wiki/` panel-by-panel manual; `windows/` passive launcher and image preparation; `.github/workflows/` release build/verification.

This project is independent of Creality. Upstream GuppyScreen license is included with its corresponding source and custom overlays. Other upstream programs retain their own licenses; obtain the vendor and upstream components from their authorized sources. The separately published R5 USB image includes the reviewed Creality base with the owner's stated redistribution permission. Private root credentials, local network profiles and owner calibration data must not be published.

[Report reproducible issues](https://github.com/darkhorseman45/K1Max-CFSC-Madman/issues) with firmware, extruder type, slot, sanitized log excerpt, software version and relevant sensor readback.

### Source checkout and reproducible archive
The Git repository stores the unchanged upstream source archive as four binary parts to fit the upload interface. Run `python3 tools/assemble-source.py` after cloning; it reconstructs and verifies the original archive against SHA256SUMS. The downloadable RC5.3 ZIP already includes the complete archive and requires no reconstruction. Run `sha256sum -c SHA256SUMS` and `python3 tools/build-release.py --out ../Alliance-K1Max-CFSC-Release-RC5.4.zip` from the release root. The GitHub Actions workflow verifies the complete tree, runs offline tests and builds a candidate ZIP; the public RC5.4 workflow builds the full archive and checksum as a downloadable release candidate. The published RC5.4 release also contains the owner-tested USB image and checksum.

### English CFS-C console (included in RC5.2)

[English console installation and rollback](addons/english-console/README.md)
translates known native Chinese diagnostics in Guppy and Fluidd without changing
the CFS-C driver, cutter behavior, macros, or underlying error codes. Install
after legacy RC5/U17 only. Fresh RC5.2 includes the reviewed translation and preview; do not stack the U17 add-on on U22. Both root installation modes are supported.

### RC5 additions
- [Permanent memory fix and double cut](wiki/Memory-and-Cutter.md)
- [Layer progress preview](addons/print-preview/README.md)
- [Automatic recovery V2](wiki/Fluidd-and-Recovery.md)
- [Release changes](CHANGELOG-RC5.md)
