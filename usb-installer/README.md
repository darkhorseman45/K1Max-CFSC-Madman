# R5 builder source (for review)

## Hardware compatibility

**Motherboard compatibility:** Physical **CR4CU220812S11** (2023 K1 Max with native CFS-C and DXC) is the owner-tested hardware. The `CR4CU220812S12` prefix in the native OTA image filename is the firmware package identifier, not proof of a physical S12 board. The reviewed firmware base is `K1MAX_V1.1.0.27.20260703`. Physical S12 boards and other revisions have not been validated by this project; do not assume compatibility. Check the PCB marking and release-specific validation before installing.

## RC5.5 / R6

The [RC5.5 release](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/RC5.5) contains the exact verified R6 builder archive. Internal directory names are retained for compatibility. The [ready-made owner-tested R6 firmware image](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.5/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img) is included; see [instructions](../wiki/RC5.5.md). R5 archive parts below are historical and unchanged.


The standalone U26-refreshed R5 kit is a separate RC5.4 release asset. It contains these builder scripts and the two checked payload archives, which are not duplicated in the ordinary software ZIP. The tested archive's internal “development” label is retained. Use the [USB installation wiki](../wiki/USB-Installation.md) for current field validation and full instructions. The ready-made image is provided separately with the owner's stated redistribution permission.

The split binary parts under archive-parts/ reconstruct the original R5 and historical U25 migration ZIPs; the release workflow applies the exact U26 updater-only rollup to the original kit. They are excluded from the software ZIP; do not copy the part files to a printer.
