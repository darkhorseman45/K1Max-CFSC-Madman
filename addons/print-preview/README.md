# Alliance Electronics — U17 Print Preview

This optional display-only U17 update aligns the print image card with the telemetry card, fits the visible model without stretching or clipping (ignoring transparent thumbnail margins), and keeps the original full-width blue percentage progress bar and numeric label. Already completed layers are revealed in original colors from the bottom up; remaining layers are shaded. It uses the existing current/total layer fields, falling back to Guppy's existing Z/metadata layer estimate when layer fields are not available. This is a 2-D thumbnail visualization, not a toolpath render; an angled thumbnail or variable layer heights may make the visible cutoff approximate. It uses a shared cached image and clipped drawing instead of allocating one full frame per layer.

Works on both the printer's physical touchscreen and the Fluidd mirror. It automatically selects the exact current U17 standard or English-console binary. Fluidd/Orca mirror integration, macros, calibration, cutter control, feed, and Klipper configuration stay unchanged. No heater or motion commands are added.

## Install

After the current print finishes, use the `addons/print-preview` folder in the extracted RC5 distribution, then over root SSH:

```sh
cd /usr/data/Alliance-K1Max-CFSC-Release-RC5/addons/print-preview
sh install-preview.sh
sh install-preview.sh status
```

The existing Guppy display wrappers are used. No firmware restart is required. Reopen the mirror if necessary.

## Restore

```sh
cd /usr/data/Alliance-K1Max-CFSC-Release-RC5/addons/print-preview
sh install-preview.sh restore
```

The original binary and its checksum are saved in `/usr/data/GuppyScreen-CFS-C-FB1-Boot/print-preview-u17-backup`. Restore before installing another package that requires the original U17 hash. If applying the optional English console update later, restore the preview update first, install the English console, then install the preview version matching the new base (remove or rename the verified previous preview backup before reinstalling for the other variant).

## Source

Only `src/print_status_panel.cpp` and `src/print_status_panel.h` are modified from their U17 baseline. Both printer binaries were built using the same MIPS toolchain and version string as U17. The English variant retains the existing English console changes. Use the installer status command to distinguish this update from base U17.
