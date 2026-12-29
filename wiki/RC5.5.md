# RC5.5 / USB R6 — changes and installation

[Release downloads](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/RC5.5) · [Wiki home](Home.md) · [USB installation](USB-Installation.md) · [Update Center](Update-Center.md) · [Validation](../VALIDATION.md)

**Motherboard compatibility:** Physical **CR4CU220812S11** (2023 K1 Max with native CFS-C and DXC) is the owner-tested hardware. The `CR4CU220812S12` prefix in the native OTA image filename is the firmware package identifier, not proof of a physical S12 board. The reviewed firmware base is `K1MAX_V1.1.0.27.20260703`. Physical S12 boards and other revisions have not been validated by this project; do not assume compatibility. Check the PCB marking and release-specific validation before installing.

## RC5.5 / R6 owner verification — December 23, 2026

- Long multicolor print with Native Handoff R1 reported finishing without errors. Native backend SHA-256 `987fa2e3c499c759f522dc5abca001196437f47714cbeb6fe4b84b5a0f6021c2`; live object reports `native-stage7-r1`, factory_feed 4 and active DXC profile.
- Live Preview R1 passed host rendering and 293 actual G-code layer boundary tests. The installed binary hash `cbbf215ee60c4028aa28601e9e4fe7f6c97c0579e9ac556c414893ff93da1017` was confirmed after reboot; live shading across a complete new physical print has not been independently reported.
- Owner built and flashed R6 (SHA-256 `40976bb1db4332fc2b31e34340c252b40cfeef010b72f8e893f93effe16e1349`), passed native validation, booted p8, archived the USB file as .installed and automatically started Barracuda. Embedded release hash `9f0f6a132783b55fdcac79ec2483992911addf3390ce7f47b4fa4ad905cce498`.
- Existing installation retained U25; owner restored the exact embedded U26 worker, confirmed U26 installed and Check updates working. Klipper reported ready; available RAM 84,768 KiB and swap zero. Fresh-stock first boot remains offline-tested rather than physically verified.
- 36 prior offline staging/calibration/native USB regression tests passed. Stock native RTOS/kernel nodes unchanged; no additional configuration or feature changes. The uploaded owner-tested .img matched the exact SHA-256 and byte count; the final software and builder ZIPs retain the exact tested candidate bytes and embedded historical labels.

## Fresh installation

Use the full RC5.5 manual ZIP or the R6 USB installer route. The normal fresh install stages Native Handoff R1, Live Preview R1, and U26 automatically. Follow the existing passive/permanent root or USB guides for compatible hardware. Preserve your individual hardware settings. See [Disclaimer](../DISCLAIMER.md).

## Existing RC5.4 installation

Do not factory reset or flash just to install the two fixes. USB only updates the bundled firmware filesystem; it preserves an existing custom installation. Apply the exact Native Handoff R1 migration from the full ZIP (`addons/native-handoff-r1/Alliance-CFSC-Native-Handoff-R1.py`), following its instructions while idle. The exact standalone Live Preview R1 installer is available as a separate release asset; it changes only the screen binary and checksum and retains its rollback copy. Verify backend and display hashes listed above. Do not install older branding packages over the R1 display. Already on both verified hashes? Leave them alone.

## U26 on a previously customized R6 printer

If you already have U26, do not run any updater restoration. On a known exact U25 installation booted from R6, use the [owner-tested U26 restoration procedure](../releases/rc55/restore-u26.md) while idle. The procedure extracts one exact hashed file from the read-only bundled release, corrects only the worker's private directory ownership/mode, preserves a backup, and does not restart Klipper or the screen. For older U25 installations without R6 the historical compatible bootstrap is described in [Update Center](Update-Center.md); do not attempt that old branding migration on R1.

## Print preview

The completed area is bright from the bottom up; the remaining model is shaded. The independent SD-file progress bar remains visible. For supported slicer layer markers the preview uses indexed G-code file positions rather than print percentage. Native layer/Z fallback is used when indexing is unavailable. This is a shaded static thumbnail, not a full 3D toolpath rendering.

## Release files

The approved manual and USB builder archives are published byte-for-byte under final filenames. Their internal RC5.5 candidate notes, legacy RC5/R5 directory names and native OTA header remain unchanged, so the tested package hashes and firmware payload do not change. RC5.4 remains available as the rollback release. [Download the exact owner-tested R6 ready-to-install image](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.5/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img) · [SHA-256](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.5/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img.sha256). Do not use the R5 image and call it R6.
