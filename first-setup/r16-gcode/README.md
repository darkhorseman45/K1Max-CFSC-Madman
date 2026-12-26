# RC5.7.8 — USB R16 G-code package

**Packaging-only edition of the published R16 setup beta.** Adds the owner's exact OrcaSlicer Machine end G-code alongside the already published, byte-identical Machine start G-code. No runtime changes.

- `Alliance-Orca-Start.gcode` — copy into Machine start G-code.
- `Alliance-Orca-End.gcode` — copy into Machine end G-code.
- Both are also included in the `profiles/` directory of the manual package and the embedded USB installer software package.
- Retain the stock filament-change, before-layer-change, layer-change and other slicer G-code fields.
- No slicer settings are overwritten automatically.

The original R16 release, U29/U30 updater, printer runtime, native firmware components, macros, calibrator, saved settings, cut length and tip-forming settings are unchanged. The only additional file is the end G-code; profile documentation and package checksums are updated to account for it.

The end sequence is owner-supplied, including conditional parking moves and native END_PRINT; it has not been independently run on hardware by this packaging build.

**Compatibility remains the same as R16:** 2023 K1 Max, physical motherboard CR4CU220812S11, reviewed July 2026 firmware base, native CFS-C and DXC. The packaged USB image uses the same native OTA filename but has a new release-specific SHA-256; verify this edition's checksum before flashing. Existing R16 users need only the standalone end G-code; no printer reinstall or migration is needed.

Original R16 release: https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/RC5.7.8-setup-beta
