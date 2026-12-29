# Alliance Electronics Sick Fish Barracuda • User Wiki

**Motherboard compatibility:** Physical **CR4CU220812S11** (2023 K1 Max with native CFS-C and DXC) is the owner-tested hardware. The `CR4CU220812S12` prefix in the native OTA image filename is the firmware package identifier, not proof of a physical S12 board. The reviewed firmware base is `K1MAX_V1.1.0.27.20260703`. Physical S12 boards and other revisions have not been validated by this project; do not assume compatibility. Check the PCB marking and release-specific validation before installing.

## RC5.5 / USB R6

- [RC5.5 changes, verification and installation](RC5.5.md)
- [R6 USB installation instructions](USB-Installation.md)
- [U26 Update Center](Update-Center.md)
- [Live print preview](Home-and-Print.md)

The older U25/R5 material below is retained as historical/rollback information.


**Serious Engineering. Questionable Mascots.**

![Guppy U17 home](../source/barracuda-u17/previews/01-home.png)

Welcome to the RC5.4 K1 Max + CFS-C manual. These are U17-derived interface guides for U25, not stock Creality instructions. The illustrations are host-rendered previews with simulated data, not photographs of a live printer.

## Getting started
- **[Download ready-to-install RC5.4 USB image](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.4/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img)** · [Checksum](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.4/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img.sha256). No build required.
- [USB firmware-style installation — R5](USB-Installation.md) — download the ready-made image, native update, automatic startup and archive verification
- [Sick Fish Barracuda U25 branding](Sick-Fish-Barracuda-U25.md) — exact existing-install migration and rollback
- [Recommended hardware & upgrades](Recommended-Hardware.md) — owner-recommended parts and Amazon links
- [Choose your installation mode](Installation-Modes.md)
- [Passive root installation — Windows SSH launcher](Passive-Root-Installation.md)
- [Permanent root installation — automatic boot and Windows/WSL builder](Permanent-Root-Installation.md)
- [Home, files, print status and controls](Home-and-Print.md)
- [Filament, spools, colors and cutter](Filament.md)
- [Path Calibration and Tip Forming Lab](Calibration-and-Tip-Lab.md)
- [Tune, Z offset, mesh and motion](Tune.md)
- [Wipe & Purge](Wipe-Purge.md) — includes RC5.1 native purge-position alignment
- [System, Wi-Fi, touch/mouse, macros and console](System.md)
- [Update Center and release process](Update-Center.md)
- [Fluidd, Orca, camera and print recovery](Fluidd-and-Recovery.md)
- [Troubleshooting and field validation](Troubleshooting.md)

Developer references: [technical manual](../TECHNICAL_MANUAL.md), [quick start](../QUICK-START.md), [Memory and native cutter](Memory-and-Cutter.md), [field finding](../docs/CUTTER-BLADE-FINDING.md), [validation](../VALIDATION.md).

## Read this first
Both passive and permanent rooted startup have been confirmed working by the owner. The owner reports final print tests passed on his 2023 S11 after the memory fix, apart from the cutter issue. The combined release remains a candidate for other hardware. Root access, exact native driver compatibility, correct physical filament path and working sensors are prerequisites. Stock and DXC extruders differ. Never adopt someone else's Z offset, filament path or cutter distance as your own. A working customized installation does not need a factory reset. No unattended update or firmware flash.

- [System Backup](System-Backup.md) — encrypted USB/internal backup, verification, export and recovery limits.
- [English CFS-C console](English-CFS-Console.md) — display-only translation included in RC5.2.

- [Permanent memory fix and native double-cut](Memory-and-Cutter.md)
- [Disclaimer and owner test evidence](../DISCLAIMER.md)
