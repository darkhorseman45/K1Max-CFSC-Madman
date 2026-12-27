# Sick Fish Barracuda RC5.7.11 — USB R19

Based exactly on published R18 for the owner's 2023 Creality K1 Max CR4CU220812S11 motherboard, CFS-C and DXC extruder, with reviewed K1MAX_V1.1.0.27.20260703 firmware. The image filename is a packaging identifier, not another tested motherboard.

## Only change from R18

DXC Calibration Recovery R1: if the post-head-switch forward feed returns a rejection or raises the native ActionError, send the existing native feeder-stop command, then abort the failed handoff instead of issuing another feed attempt or a rejected IDLE mode command. The successful handoff, 3 mm initial feed, incremental calibration trials, 120 mm at F450, normal print tool changes and cutter handling are unchanged.

The owner installed this precise maintenance patch, fully power-cycled the printer/CFS-C to clear persistent FS2840 rejection and recalibrated slot A successfully: 3 mm post-switch feed, 110.26 mm measured pull. The failure-stop branch was verified offline; the loss of head-switch detection itself was not diagnosed by this patch.

All R18 functionality, default formulas, file permissions, saved settings, stock firmware kernel/RTOS, and screen binary are retained. The panel update performs **no writes** to tip profiles or other configuration. It accepts either the exact R18 calibrator or the exact already-installed Calibration Recovery R1 calibrator.

## Update Center

Existing R18/U33 installations: while idle, unloaded and heaters off, install U34 (worker-only bridge), check again, then install U35 (calibration recovery). U35 restarts Klipper once if the calibrator needs replacement; if the exact standalone patch is already installed, no additional Klipper restart is requested. Fresh USB/manual R19 installations include U35 directly.

U31 and U32 installations use the existing U32/U33 upgrade route first, on their supported unmodified baselines. R18 assets remain available. The new combined USB image and panel delivery are offline-validated, not yet physically tested on a printer.
