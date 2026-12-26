# OrcaSlicer Machine G-code — R16

Use the two files in this directory as a matched pair on the reviewed 2023 K1 Max CFS-C/DXC configuration:

- **Machine start G-code:** `Orca-K1Max-CFSC-Start-Saved-Z.gcode` — unchanged from R16; uses native initialization, saved Z offset, saved wipe and selectable fixed/adaptive purge.
- **Machine end G-code:** `Orca-K1Max-CFSC-End.gcode` — the owner's exact supplied end-print sequence; includes the conditional Z/XY parking and native `END_PRINT`.

Copy each file into its respective field under OrcaSlicer **Printer settings → Machine G-code**. Leave the stock filament-change, layer-change and other G-code fields unchanged. Do not concatenate the files or add a duplicate wipe/prime line. Confirm your own saved wipe/purge geometry, travel clearance and Z offset first.

`WIPE-PURGE-START-GCODE.txt` is a retained historical example; use the current .gcode start file instead. This release does not overwrite any existing slicer settings or printer macros.
