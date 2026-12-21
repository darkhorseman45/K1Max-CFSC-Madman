# RC4 validation status
## Evidence from the owner's printer
- U17 interface and moving header button work in Fluidd and Orca.
- Four-slot manual load/unload, alignment, permanent offset, Tip Lab, wipe/purge and prior UI features were reported in use; each configuration is printer-specific.
- Camera returned clients=0, capture_running=false after viewers disconnected; it started with a viewer and stopped automatically afterward.
- V6 is installed on the reviewed DXC setup. The latest preflight reported RIGHT=1, cutter/head empty, latch clear, 37 mm in box.cfg. The idle camera was off, and reported available memory approximately 77 MiB.
- The owner reported the same filament interference on original and new cutter blades and that correcting clearance removed the audible scrape. The long multicolor run after that correction is pending. Do not represent a passing preflight as a finished print.
- Prior power-loss recovery did not restore a usable physical Z height; full restart recovery is **not qualified**.
## Release gate
A full fresh install and power-cycle on each exact native firmware fingerprint, each extruder configuration, completed long multicolor print, independent calibration, paused recovery, and camera/wifi regression are required before calling the package stable. Do not deliberately jam the printer. See TEST-RESULTS.txt and component host tests for simulated evidence; those are not hardware validation.
