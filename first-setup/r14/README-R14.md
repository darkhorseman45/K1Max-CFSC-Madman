# Sick Fish Barracuda RC5.7.6 / USB R14

This separate prerelease combines the existing R12 first-setup screen with the
owner-tested R13 DXC calibrator and the final print-only R2 handoff.
The owner reported excellent multicolor transitions, with no visible angel hair
or residual filament, after installing R2 and the PLA/PLA-Silk unload fix.

## Changes
- DXC calibration: existing successful gentle handoff, 3 mm starting feed,
  +1 mm recoverable retry, 120 mm total at F450; continuous automatic feeding
  stays off during calibration. No machine-specific measured lengths included.
- DXC print tool changes: calibrated E assist at F450, native buffer feeding;
  the conflicting independent CFS command is removed. On a failed load, the
  native emergency-stop request is issued. Native retries and pause behavior
  otherwise remain. If a motor continues running, switch off the printer.
- Generic PLA and Generic PLA-Silk: simplified shaping catalog, consolidated
  withdrawal, 208 C and final withdrawal F480 in the DXC print unload path.
  Other catalog entries stay unchanged. Tip Lab editor and backend allow
  +/-40 mm per movement.
- Native stock L prime line suppressed; slicer must provide its own prime line.
- 40 mm native cut length for fresh USB setup; no hard-coded owner Z offset.
- Keep R12 touch-first calibration, return to the wizard, actual wizard mascot,
  busy-face animation, existing Fluidd access code after verified touch
  calibration, and separate X/Y frequency measurement. Fluidd mirror server
  accepts both the existing browser tap/drag and native touch event formats.
- Persistent startup fixes Python stdin when invoked from native S51user;
  standard memory tuning, Fluidd and Sick Fish autostart retained.
- No new machine configuration, guides, guards, or hardware movements added.

## Existing working printers
Do not flash or wipe. If the print R2 and 208 C unload are already installed,
leave them in place. For the owner's exact screen, the separate
Alliance-SickFish-Wizard-Mirror-R1.py fixes the wizard tile and remote clicks
with checksum checks, backups and rollback; reboot while idle afterwards.
Other screen versions are deliberately not overwritten by that updater.

## Fresh manual / USB installation
Only the reviewed K1 Max S12 July 3 2026 native base has been used for this
combined build. Finish stock first setup, enable CFS-C using the stock UI,
connect the feeder, make sure the machine is idle and unloaded. Use the new
manual ZIP or USB image from this release, not files mixed with older builds.
The regenerated USB OTA uses the same native 20261224 filename as R12/R13;
verify this release's checksum and remove older OTA files from the USB stick.
Manual: follow QUICK-START.md, including the fresh-activate command (instead
of activate) to stage the catalog, cut length and setup wizard before/after the
single controlled core activation. The manual ZIP does not bundle Fluidd.
Do not copy the owner's saved +0.150 mm offset to other printers; each printer
needs its own Z calibration.

## Verification
Selected physical results: owner confirms R2 print color changes, smooth
calibration, and no visible residual/angel hair. The combined fresh USB
installation and final screen/mirror update have not been tested on hardware.
Offline staging, checksum, syntax and targeted profile/print-handoff checks
must pass before publishing. Keep the older stable release available.
