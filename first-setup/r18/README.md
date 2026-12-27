# Sick Fish Barracuda RC5.7.10 — USB R18

Target: the 2023 Creality K1 Max test machine with CR4CU220812S11 motherboard, CFS-C, Unicorn hotend, DXC extruder, and the reviewed K1MAX_V1.1.0.27.20260703 firmware. The image filename is a packaging identifier, not a claim that other motherboard versions have been physically validated.

Only the following changes from R17 are included:

- Owner-tested Generic PLA-Silk three-step Tip Lab profile: pull -40 mm at F3600, 0 s, -14°C offset; push 1 mm at F225, 2 s, 0°C offset; pull -26 mm at F500, 0 s, -22°C offset. Net withdrawal 65 mm. At the observed 220°C material target the two temperature targets are 206°C and 198°C.
- The saved Tip Lab profiles are the actual print unload profiles: no hidden hardcoded temperature/movement substitutions. Generic PLA's previously working 208°C/F480 default is encoded in the profile. Existing custom profiles are preserved by the panel update; only recognized old defaults migrate.
- The already-tested native Silk pullback retries, native second dry cutter cycle after successful rewind, and successful print completion reset (keeps the stored G-code available for reprinting).
- Fix ownership of form_tip.json to creality:creality so Tip Lab can save; preserve its mode. No recursive permission changes.
- Update Center delivery of the exact reviewed backend via U32 (updater bridge) then U33 (R18 backend). Both use the identical R17 screen binary. Check updates again after installing U32. Install only while idle, unloaded, with heaters off. U33 restarts Klipper once if needed; it preserves the saved wipe/purge, Z, mesh, network, cut length and all other settings.

Fresh USB/manual installation uses U33 directly. The existing U31 GUI-only updater must first install U32; direct upgrade is limited to the matching R17/U31 screen and the recognized R17 or approved standalone calibrator revisions. Earlier releases must follow their existing upgrade path or the documented fresh-install procedure. Do not flash on unsupported hardware.

The owner tested the backend patch and the new Silk profile on the target printer. The packaged USB image and new panel upgrade route are offline validated, not yet physically flashed or exercised on a second machine. Existing R17 assets remain available.
