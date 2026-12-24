# Sick Fish Barracuda RC5.5 — USB R6 / U26

**The actual ready-to-install R6 firmware image is included. No WSL builder required.** This is the exact 224,167,016-byte image built, validated and installed by the owner, uploaded and independently checksum-verified. Native filename: `CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img`.

- SHA-256: `40976bb1db4332fc2b31e34340c252b40cfeef010b72f8e893f93effe16e1349`
- Native Handoff R1: removes the old local handoff override, keeps the conditional native 4 mm stage-7 feed and existing cutter sequencing.
- Live Preview R1: completed layers are bright from the bottom upward; remaining layers are shaded. The separate progress bar stays visible.
- Original U26 Update Center is included; fresh installs need no manual bootstrap. RC5.5 is a full release, not a U-number incremental touchscreen update.
- All other firmware, hardware configuration, printer settings, native kernel/RTOS, camera, memory tuning, and Fluidd are unchanged. Swap/ZRAM is not included.

## Install
Only for the reviewed 2023 K1 Max + native CFS-C, board **CR4CU220812S12**, stock firmware base **V1.1.0.27.20260703**. Verify the SHA-256 against its sidecar, back up first, copy the native-named .img into a FAT32 USB root without other .img files, insert while idle and accept the native touchscreen update. Do not interrupt power. After successful installation the image is archived as .installed and Barracuda starts automatically. Follow the [USB guide](https://github.com/darkhorseman45/K1Max-CFSC-Madman/blob/main/wiki/USB-Installation.md). Fresh installers preserve individual hardware settings; do not adopt another user's calibration.

Existing customized installations are **not overwritten** by USB first boot. Apply the two exact component migrations only if necessary; [RC5.5 instructions](https://github.com/darkhorseman45/K1Max-CFSC-Madman/blob/main/wiki/RC5.5.md) explain that route. An existing exact U25 worker can be restored to the bundled U26 using the documented owner-tested procedure. RC5.4 remains available as rollback.

## Verification
The owner reported a long multicolor print completed with Native Handoff R1, native R6 validation/installation/automatic USB archival and boot succeeded, both component checksums matched, and U26 Check updates worked after restoring the exact worker. The live shading binary passed host simulation and 293 actual G-code layer boundaries; complete live-shading behavior during a subsequent physical print and clean-stock physical first-boot provisioning have not been separately established. The software and builder archives have exactly the approved tested candidate bytes; internal historical labels and original native header/version remain intact. No kernel expansion or experimental changes.

[Wiki](https://github.com/darkhorseman45/K1Max-CFSC-Madman/blob/main/wiki/Home.md) · [Validation](https://github.com/darkhorseman45/K1Max-CFSC-Madman/blob/main/VALIDATION.md) · [Disclaimer](https://github.com/darkhorseman45/K1Max-CFSC-Madman/blob/main/DISCLAIMER.md)

Independent community modification, not official Creality firmware. Distributed with the owner's stated permission to redistribute the reviewed vendor base. Use at your own risk; Alliance Electronics is not responsible for bricked, destroyed, mutilated or damaged hardware or data loss, to the extent permitted by applicable law.

Old hardware never dies. The Madman just modifies it. Remember: **STOCK SUCKS!**
