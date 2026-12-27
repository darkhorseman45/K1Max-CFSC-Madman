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
