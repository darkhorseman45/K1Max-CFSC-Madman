Alliance Electronics Sick Fish Barracuda — Live Preview R1 (standalone test)
For the reviewed U25 branding binary used by RC5.4 / U26 only.

Changes only the touchscreen display executable and its checksum record.
The shade is now set by current layer rather than by the highest estimated
Z reached. For compatible local Orca/Prusa G-code, an index of layer
boundaries is built once; file_position then updates the layer live. Native
layer status or the existing Z estimate provides a fallback for files
without compatible markers. The preview is still a 2D thumbnail and the
bottom-to-top shade is an approximation, not a 3D toolpath viewer.
The percentage progress bar, controls, firmware, CFS, configuration and
updater are unchanged. No Klipper restart or printer reboot is required.
The update is a test candidate: no changes have been published to RC5.4.

INSTALL AFTER THE PRINT FINISHES
1. Extract this folder, then transfer the folder to /usr/data with WinSCP.
2. In PuTTY:
   cd /usr/data/Alliance-Sick-Fish-Live-Preview-R1
   sh install.sh
3. Open the print preview during the next print. Both the touch panel and
   its remote mirror should show the new layer-synchronized shading.

CHECK
   sh install.sh status

ROLLBACK (printer idle)
   sh install.sh restore
The original exact binary and checksum record are preserved in
/usr/data/GuppyScreen-CFS-C-FB1-Boot/live-preview-r1-backup.

Build: reviewed original MIPS executable reproduced byte-for-byte before
the display source change. Only print_status_panel.o was recompiled.
