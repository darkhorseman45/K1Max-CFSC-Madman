# Madman Industries — K1 Max CFS-C RC2
## Quick Start: from clean printer to first print

For rooted Creality K1 Max with CFS-C, target host firmware 1.0.0.26 or 1.0.0.27. Read this guide before installing anything. This is a release candidate, not a replacement Creality firmware; unknown configurations are deliberately rejected.

### 1. Start with a clean factory baseline (required for a new RC2 installation)
If you are already running the working customized Madman/Guppy build, **do not factory-reset or reinstall just to get RC2**. Use the audit and preserve that working setup.

For a new install:
1. Finish any print; unload the filament normally, allow the hotend/bed to cool, and remove prints and tools from the plate.
2. Back up important G-code, slicer profiles, printer settings, config files, color/material settings, calibrated offsets and any custom startup files to your PC. Take note of the firmware version, extruder model, plate and CFS-C configuration. A factory reset may erase local settings, calibration, network configuration and saved data. Do not restore the old full configuration over a clean setup.
3. Use the printer's stock touchscreen factory-reset option in its settings (wording/location can differ by firmware). Finish the first-run stock setup and any required native calibration. Reconnect networking and verify CFS-C detection in the stock interface.
4. Confirm the printer has **native Creality CFS-C functionality**, all four slots correctly identified, and that native loading/unloading works normally. Finish unloaded and idle.
5. Enable root access using the firmware's available root-access option, accepting its on-screen terms. Record the current IP address. Rooting and factory reset are separate actions; confirm root still works afterward.

**Why reset?** Old CFS-C and extruder experiments, conflicting calibration values, previous macros, old Fluidd overlays, modified bytecode and startup hooks can invalidate assumptions about the machine, create duplicate services, retain incorrect feed lengths, or cause unexpected behavior. A clean native baseline makes calibration meaningful and gives you a recoverable starting point. RC2 also checks the native controller SHA-256, active services, display and sensor state. Resetting is not a guarantee that a modified firmware image, bind-mount hook or arbitrary root-owned file is gone. If an audit identifies remnants, stop; restore the appropriate known-good native system using a separately validated recovery method. Never delete arbitrary files or flash firmware just to bypass a refusal.

### 2. Prepare your PC
- Windows: WinSCP for SFTP and PuTTY or Windows OpenSSH for SSH. The included Windows launcher can open Fluidd after passive startup.
- Printer SSH normally uses port 22 and the root account. Tony reports the common factory root password as `[the model-specific root credential]`, including 2025 units he is aware of. This is not guaranteed for every unit/firmware; use the password actually shown or configured for your printer. Do not submit it in a support log, embed it in a script, or expose SSH to the internet. Use a trusted LAN and change shared/default credentials where supported.
- PC and printer must be on the same trusted LAN. Save the printer's IP shown on the printer.
- Obtain the official Fluidd v1.38.2 release asset `fluidd.zip` using the link or Windows utility in README.md. Rename it `fluidd-v1.38.2.zip`.

### 3. Stage RC2 (no compilation on the printer)
Extract the small Core ZIP (or the full RC2 ZIP) on your computer. Upload the folder `K1Max-CFSC-Release-RC2` to `/usr/data/` with WinSCP and place the Fluidd ZIP directly in `/usr/data/`. The large source archive is for developers; use the Core ZIP for normal installation. Keep at least 220 MiB free **after** uploading. Do not upload both packages.

Connect as root with SSH and type:
```sh
cd /usr/data/K1Max-CFSC-Release-RC2
sh install.sh audit
sh install.sh check --firmware 1.0.0.27 --mode passive --remote
```
Substitute 1.0.0.26 if that is the host firmware shown in the printer's About screen. Do not confuse CFS accessory firmware with host firmware. If anything says STOP, fix the reason rather than bypassing checks.

### 4. Install and start
```sh
sh install.sh install --firmware 1.0.0.27 --mode passive --remote
sh /usr/data/K1Max-CFSC-Release/start-passive.sh
```
This stages local software and starts the validated native wrapper, Fluidd, and the Guppy screen; no automated movement, heating or filament calibration is initiated. Passive start is the recommended first test (no permanent firmware changes). On reboot the passive startup command must be run again or use the included Windows launcher. For permanent startup, see the separate persistent-hook section in README.md; it requires the mode selected during a clean installation and validated offline recovery.

### 5. Check the Barracuda desktop and mirror
- Open `http://PRINTER-IP:4408/` in your browser. Click Guppy Screen.
- Get the one-time local mirror access code by SSH:
```sh
cat /usr/data/GuppyScreen-CFS-C-FB1-Boot/remote-control.key
```
Enter it in Fluidd; the browser remembers the code. It is different from the SSH password.
- Verify the Madman Industries credit, Barracuda mascot, all tile borders, temperature graphs, navigation and touchscreen. Use the target/mouse alignment tool for each input separately.
- Settings > System > Display Sleep defaults to Never. Choose another timeout only if desired. U6 keeps calibration panels awake and consumes the wake gesture.
- Supervise a native load/unload on each slot, verify both sensors acknowledge completion, confirm CFS colors and camera. Only cycle the cutter with an empty path. Stop if grinding or unexpected movement occurs.

### 6. Enable Z-offset and optional service macros
After the physical checks succeed, finish all operations, unload the path and remain idle:
```sh
cd /usr/data/K1Max-CFSC-Release-RC2
sh install-extras.sh --confirm-tested
```
This checks the specific native hardware/geometry and installs the 99 macro pack, then performs one idle Klipper restart and categorizes macros in Fluidd. The paper test and saved-Z function require this pack and its commands to be active. If the geometry, sensor or command checks refuse installation, do not bypass them.

### 7. Calibrate your own printer
Use the CFS-C calibration panel (Settings > CFS-C Calibration). Choose **your** actual extruder (DXC or stock Creality), and measure using native load/unload and wheel/sensor feedback. Follow the panel's guided steps, test one slot first, review its candidate, then test all slots as directed. Do not copy a different printer's tube length or six-mm post-feed; saved changes must be based on your hardware. Keep the printer supervised, stop on grinding, sensor disagreement or failed unload. The calibrator backs up `box.cfg` and uses a bounded feed adjustment; read the Technical Manual for limitations and rollback. Never apply uncertain measurements.

For paper Z-offset: Home > Printer Tuning (fourth sidebar icon) > Z Offset. Follow the gauge workflow in the Technical Manual and save the verified offset. Keep the bed clear during homing and mesh. Check the stored value, then insert the `KMAX_Z_OFFSET_APPLY` call in Orca after native START_PRINT and tool selection at safe Z, before the prime line. The supplied profile is optional; do not use it without the active macro pack and a verified offset.

### 8. First print
Make a small supervised first-layer test with known filament, then a short multicolor test. Inspect all four unloads, changeovers and first layer. Stop immediately if motion or extrusion is abnormal. Verify your saved offset persists after a normal restart and that the first layer is correct. Then proceed to a normal job.

### 9. Optional rollback
While idle and unloaded:
```sh
sh /usr/data/K1Max-CFSC-Release/disable-and-restore.sh
```
This disables our startup and restores the native controller/display. It keeps backups; optional macro pack and calibration settings have their own rollback procedures in the Technical Manual. Remove the slicer offset macro call before printing if removing the macro pack. Do not delete the native backup while its loader is active.

**Already using Madman Barracuda U6?** There is no upgrade required to your working physical printer from this RC2 fresh install; preserve your configuration. The release consolidates the tested display and other earlier components for new setup. A fresh installation on each supported host/extruder combination still needs hardware validation.
