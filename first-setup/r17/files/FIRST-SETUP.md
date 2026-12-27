# Sick Fish Barracuda — RC5.7.9 setup beta / USB R17

**Hardware:** Owner's 2023 Creality K1 Max with physical motherboard `CR4CU220812S11`, CFS-C and DXC extruder; July 2026 base firmware `K1MAX_V1.1.0.27.20260703`. This revision deliberately rejects unreviewed native module fingerprints. No claim of compatibility with other boards or firmware.

## Changes since R16

- Native bed mesh selector: Off, Full, Adaptive from the screen; saved choice, no extra probing added by Orca.
- Touchscreen Resume repair; failed resume attempts re-enable the button when the printer remains paused.
- EOF-only native virtual SD patch: retain END_PRINT unloading and cooldown, suppress the automatic firmware restart at successful EOF. No error or emergency protections bypassed.
- Preserve the validated START_PRINT Home R1 ordering: explicit XYZ home before heating; native post-wipe Z home; no secondary XY motor release/rehome. The experimental homing/post-mesh motion patches are not included.
- Screen initialization handling during native operations and mesh calibration; final Direct Z Offset R1 screen with direct saved offset entry and separate 0.01, 0.05, 0.10, 1, 5, 10, 20, 30, 40, 50 mm bed jogs with live physical travel checks.
- Fresh defaults: 40 mm cut length and Generic PLA third shaping step (-10 mm at F3600) dwell increased from 1 to 3 seconds. Both Generic PLA and Silk retain 208°C tip forming; Silk untouched. DXC 3 mm starting calibration, 120 mm at F450, gentle handoff, final withdrawal and cutter sequence unchanged.
- Existing R16 guided saved wipe, adaptive/fixed purge, custom startup and owner-supplied end G-code, auto-start Fluidd and screen and setup wizard retained. No private saved wipe, mesh, Z offset, network settings or credentials are shipped.

The owner reported successful multicolor printing and installed the Direct Z update. The three-second Generic PLA dwell was applied and saved on his printer; its removal of the remaining white tails is still undergoing physical validation. The owner also physically corrected the Creality cutter's filament path. This software release does **not** implement or replace that hardware correction; follow manufacturer guidance for cutter service. Fresh combined USB flash is not yet physically tested. The release is a setup beta and must pass offline packaging and native-fingerprint checks.

Use the USB installer for fresh supported stock systems only. Existing users should not reflash for an incremental patch; R16 installed systems should use the separate reviewed maintenance instructions when released. In particular, this release is **not** an in-place Update Center transport for U30. Preserve your backup and existing calibration. Do not install while printing.

---

# Sick Fish Barracuda RC5.7.8 — USB R16
**Owner-tested wipe/purge and homing fixes. Fresh-stock combined USB image is an offline-verified setup beta, not a new physical flash validation.**

This release carries forward R15 with only the following approved changes:

- Exact owner-tested screen, including wizard mascot, busy indicator, touch setup, guided wipe save and 20/50 mm XY jogs, absolute positioning, selectable adaptive purge, and reconnect-safe guided homing completion. A completed home is verified by a command-specific token without resending motion.
- Saved-coordinate native nozzle cleaning. The wipe must be configured on each printer before printing. With no saved profile, native nozzle cleaning stops with an explicit message rather than silently using stock coordinates. The owner must verify pad clearance and teach both endpoints under supervision.
- The existing adaptive purge setting translates the saved line geometry and retains its extrusion amount, lengths, pass count and speed. It is OFF until selected in Wipe & Purge. The supplied Orca start G-code passes first-layer bounds; reslice after updating.
- The existing, separately owner-tested cutter recovery R2 changes are included exactly, with 35 mm cut length, 208 C tip-forming target, native feed state and previous 3 mm starting calibration / 120 mm F450 extrusion behavior retained.
- No changes to the R15 update-center worker, camera, Fluidd, networking, offset defaults, native motion limits, kernel/RTOS, power recovery, or other settings. Private saved profiles, access codes and IP addresses are not distributed.

## New installations
Use the USB image only on the matching reviewed July K1 Max CFS-C S12 firmware and hardware. Check the SHA-256 associated with this release, not a prior image with the same native filename. The USB builder ZIP is also supplied. Existing installations are preserved by first-boot; do not use a fresh install to overwrite an already working printer.

Follow the first setup wizard and save your own wipe and purge profiles. Configure the offset on your own machine. For adaptive placement, copy the provided Orca machine start G-code and enable the Adaptive option after confirming the purge path and first-layer bounds. Do not use an older stock L prime-line snippet.

The exact owner-tested screen SHA-256 is `3e27ec0e6f6987f69660646e1ad5a55f50b4b5008393dc1ee2980f65044cb638`. The builder reconstructs it byte-for-byte from the published R15 display and a verified delta. Source overlays are included for audit and reproduction. The build report records every changed embedded file. USB rebuild checks compare every native filesystem member and the kernel/RTOS bytes to the prior published image.

**Verification scope:** The owner reported that guided setup, wiping in the saved location, purge in front of the print, and homing worked on his existing printer. The consolidated fresh USB installer is tested offline; a complete long multicolor print and clean-stock physical provisioning are not being claimed as newly verified. The older release remains available.

---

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

