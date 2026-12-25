# Sick Fish Barracuda RC5.7.5 setup beta / USB R13

Incremental development release based on the verified RC5.7.4 USB R12.
The DXC calibration handoff was physically tested by the project owner on a
K1 Max CFS-C with DXC: smooth engagement, no grinding observed.

- Includes the owner's current incremental DXC calibrator, rather than
  applying the gentle handoff patch to the earlier, incompatible R12 calibrator.
- During DXC calibration, turn the gears at F450 when the head switch has
  been detected, overlapping the existing bounded CFS forward pulse.
- 3 mm start, 1 mm increments on the existing recoverable retries, 120 mm
  commanded extruder movement per successful attempt (including gear assist).
  Automatic continuous CFS feeding remains off for calibration.
- This is not a synchronized print color-change handoff. Native stage-7
  loading remains separate from the new calibration handoff. The prior
  working calibrator uses a 6 mm native stage-7 default (R12 used 4 mm).
- Exact owner-tested calibrator also retains the existing calibration-only
  208 C unload temperature for Generic PLA and PLA-Silk and the prior
  controlled unloading behavior; saved tip-profile JSON is unchanged.
- R12 screen, tip profile catalog, cut length, first setup, macropack,
  firmware kernel/RTOS and other runtime files are unchanged. No owner's
  calibration results, Wi-Fi settings or machine-specific saved settings
  are copied to the installer.
- The complete new USB image must pass offline checks; fresh installation
  and operation have not been physically verified. This is a separate
  prerelease, not a replacement for the stable release.
- Fresh stock July 3 S12 only. Use only this release's verified OTA image
  on the USB stick, not a mixture of earlier releases. The OTA filename
  is intentionally the same as R12. Already working installations do not
  need reflashing.
