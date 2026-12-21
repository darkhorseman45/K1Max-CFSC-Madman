# Alliance Electronics • Barracuda
**Serious Engineering. Questionable Mascots.**

## K1 Max + CFS-C release candidate 4 (RC4)
<img src="docs/assets/alliance-home.png" width="800" alt="Alliance Electronics Barracuda home screen showing mascot artwork and categorized sidebar">

A single, checksum-verified distribution of the Guppy U17 touchscreen, native CFS-C extensions, all configuration panels, Fluidd integration, on-demand camera, profiles, update tooling, original art and source code.

**Status:** Release candidate, not vendor firmware. The owner confirms both passive and permanent rooted startup work on his K1 Max. Long multicolor reliability remains under investigation, and the complete fresh-install matrix is not yet qualified. Do not install or update during a print.

- [Quick start](QUICK-START.md) — installation and initial setup
- [User wiki](wiki/Home.md) — instructions for each panel, troubleshooting and recovery
- [Choose your installation mode](wiki/Installation-Modes.md)
- [Passive root installation](wiki/Passive-Root-Installation.md) — includes the Windows SSH launcher
- [Permanent root installation](wiki/Permanent-Root-Installation.md) — includes the Windows/WSL boot-hook builder
- [Updates and release process](wiki/Update-Center.md)
- [Technical manual](TECHNICAL_MANUAL.md) — implementation, file map, architecture
- [Cutter V6 and hardware finding](docs/CUTTER-GUARD.md)
- [Validation status](VALIDATION.md)

## Installation in brief
**A working customized printer does not require a factory reset.** Keep your existing validated startup configuration, per-slot profiles, saved offset, spool information and networking. Finish the current print before making changes.
1. Extract the RC4 archive on your PC; transfer the directory to /usr/data.
2. New clean stock install: follow the quick start and audit, check, install, activate, extras and optional Wi-Fi sequence. Root access is a prerequisite. Obtain upstream Fluidd separately. Choose passive or permanent mode.
3. Existing U14–U16: use `sh install.sh upgrade-check` and `sh install.sh upgrade` while idle. U17 owners already have the same screen binary. For a matching legacy Fluidd installation only, `sh install.sh companions` applies the header fix and stages the camera update, with separate backups.
4. Guard V6 is supplied under addons/cutter-v6. Its exact native driver and earlier V5 prerequisite must match. It is **not** blindly applied to an unknown fresh stock controller. See the compatibility matrix in the wiki.
5. For compatible future UI releases, `sh install.sh update-check` and `sh install.sh update` check GitHub and automatically verify, back up and install the three reviewed GUI files. The panel's Download update remains a verified staging action; Fluidd's Update button already handles the web transaction. No downloaded installer is blindly executed. No background firmware update.

## Feature map
- Home: live temperatures, graphs, print/file status, homing, extrusion, light, fan/actions.
- Filament: Change Filament, Spool Setup, Colors/Cutter, Manual Extrude, Path Calibration, Tip Forming Lab, Dryer Monitor, Wipe & Purge, Spoolman.
- Tune: Z Offset, Bed Mesh, Fine Tune, Homing, Input Shaper, Belts/Shake, Limits, TMC Autotune and Metrics.
- Macros and Console: categorized commands, direct console and readbacks.
- System: Wi-Fi/IP, printer selection, Touch & Mouse, System Info, Update Center, Power Devices, service restarts.
- Fluidd: authenticated Guppy mirror in the header beside the printer name; remembers control authorization locally; shared live on-demand camera.
- Optional tools: Windows passive SSH startup, persistent SquashFS hook builder, test suites, slicer profiles and historical release notes.

## Repository layout
`payload/` ready runtime assets; `runtime/` boot/update control; `addons/` optional exact-baseline components; `optional/` macros and auxiliary tooling; `source/` upstream source archive, custom source overlays and artwork; `profiles/` slicer examples; `tests/` offline tests; `wiki/` panel-by-panel manual; `windows/` passive launcher and image preparation; `.github/workflows/` release build/verification.

This project is independent of Creality. Upstream GuppyScreen license is included with its corresponding source and custom overlays. Other upstream programs retain their own licenses; obtain the vendor and upstream components from their authorized sources. No proprietary Creality firmware image, private root credentials, local network profile, or owner calibration data should be published.

[Report reproducible issues](https://github.com/darkhorseman45/K1Max-CFSC-Madman/issues) with firmware, extruder type, slot, sanitized log excerpt, software version and relevant sensor readback.

### Source checkout and reproducible archive
The Git repository stores the unchanged upstream source archive as four binary parts to fit the upload interface. Run `python3 tools/assemble-source.py` after cloning; it reconstructs and verifies the original archive against SHA256SUMS. The downloadable RC4 ZIP already includes the complete archive and requires no reconstruction. Run `sha256sum -c SHA256SUMS` and `python3 tools/build-release.py --out ../Alliance-K1Max-CFSC-Release-RC4.zip` from the release root. The GitHub Actions workflow verifies the complete tree, runs offline tests and builds a candidate ZIP; optional dispatch creates a draft prerelease only.

### English CFS-C console (optional U17 add-on)

[English console installation and rollback](addons/english-console/README.md)
translates known native Chinese diagnostics in Guppy and Fluidd without changing
the CFS-C driver, cutter behavior, macros, or underlying error codes. Install
after RC4, while idle. Both root installation modes are supported.
