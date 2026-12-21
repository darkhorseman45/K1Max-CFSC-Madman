# RC4 validation status
## Verified rooting and startup methods
- The owner confirmed on December 21, 2026 that **both passive root and permanent root work correctly** on his K1 Max + CFS-C. Passive uses the Windows SSH startup; permanent uses the SquashFS boot hook and starts after reboot without the launcher.
- The installed startup methods are distinct from the RC4 fresh-install matrix and the permanent image builder's manual deployment step. The included builder performs backup, rebuild, verification and staging, not a raw flash write.

## Evidence from the owner's printer
- U17 interface and moving header button work in Fluidd and Orca.
- Four-slot manual load/unload, alignment, permanent offset, Tip Lab, wipe/purge and prior UI features were reported in use; each configuration is printer-specific.
- Camera returned clients=0, capture_running=false after viewers disconnected; it started with a viewer and stopped automatically afterward.
- V6 was tested on the reviewed DXC setup, then all cutter guards were removed on December 21. The owner changed the configured cut/retraction length from 37 to 50 mm to investigate retained offcuts; 50 mm is the native driver's compiled fallback, not a verified factory file value or universal recommendation. Other custom UI and calibration components were retained.
- The owner reported the same filament interference on original and new cutter blades and that correcting clearance removed the audible scrape. The subsequent long multicolor attempt failed again, including a stage-5 load error. After guard removal, native slot C produced a five-port feed failure before the cutter. Multicolor reliability is still being investigated; neither cut/retraction setting is qualified as a universal fix. Do not represent a passing preflight as a finished print.
- Prior power-loss recovery did not restore a usable physical Z height; full restart recovery is **not qualified**.
## Release gate
A full fresh install and power-cycle on each exact native firmware fingerprint, each extruder configuration, completed long multicolor print, independent calibration, paused recovery, and camera/wifi regression are required before calling the package stable. Do not deliberately jam the printer. See TEST-RESULTS.txt and component host tests for simulated evidence; those are not hardware validation.
