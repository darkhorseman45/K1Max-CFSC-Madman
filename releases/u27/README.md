# U27 — Sick Fish Barracuda Resume button

Touchscreen-only incremental update for RC5.5 with the original U26 worker and Live Preview R1 installed. Resume remains disabled while its RPC is outstanding; once the response arrives the display explicitly queries the printer's pause state and restores Resume if still paused, or displays Pause if printing resumed. Repeated pause notifications cannot queue another Resume while the request is pending. Reconnection/new print resets pending UI state. No automatic retry or new printer command other than the read-only state query.

**Install:** finish or cancel the current job, open System > Update Center > Check updates > Install update. The existing U26 updater verifies the exact baseline and restarts only the touchscreen. U27 is not a firmware flash. RC5.5 stays the latest full release, and the existing USB image and software archive are unchanged. A different U26 binary (e.g. RC5.4 without Live Preview R1) will be rejected by the exact baseline check.

Only the touchscreen binary, its checksum and Update Center version marker are replaced. No CFS-C, Klipper, camera, calibrations, kernel, or printer configuration changes. Cross-compiled for the reviewed MIPS32 target and update archive checked. No physical printer test was requested or performed.
