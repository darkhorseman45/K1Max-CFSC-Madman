# Permanent root installation — automatic startup

[Wiki Home](Home.md) · [Compare installation modes](Installation-Modes.md) · [Passive root installation](Passive-Root-Installation.md)

**Owner-verified:** Tony reports that permanent rooted startup works correctly on his K1 Max + CFS-C, including startup after a full power cycle without a Windows launcher. Both passive and permanent modes are established working methods on his printer. This statement is about the root/startup method, not approval of every RC5 component or firmware combination.

## What permanent root means

Enable root using the printer's native supported function first. The permanent method adds a startup hook to the printer's own SquashFS system image. At normal boot, `S51user` calls the persistent executable `/usr/data/patch.sh` before native Klipper startup. The release hook applies its reviewed bind mount synchronously and starts the display and network services in the background. Guppy and Fluidd can then start automatically on every boot, without a PC or SSH launcher.

The root privilege itself is not granted by this builder. It prepares a compatible boot hook on an already root-accessible printer.

## Included Windows/WSL program

- [Start-BootHook.cmd](../windows/permanent-boot-hook/Start-BootHook.cmd) — Windows launcher.
- [Start-BootHook.ps1](../windows/permanent-boot-hook/Start-BootHook.ps1) — menu and Linux path handling.
- [boot_hook.py](../windows/permanent-boot-hook/boot_hook.py) — printer inspection, original partition backup, image preparation, verification, staging.
- [Builder manual](../windows/permanent-boot-hook/README.txt) — detailed requirements, backup layout and command-line usage.
- [boot-hook.sh](../runtime/boot-hook.sh) — installed printer-side boot hook.

Keep the entire `windows/permanent-boot-hook/` folder together. The builder automates image preparation and upload; it intentionally does **not** raw-write the live flash or change the boot slot. Deploying the verified image is a separate operation described below.

## Preparation

1. Confirm the printer is a K1 Max with native CFS-C, the actual host firmware, actual extruder, and root SSH access. Support is checked using the exact native fingerprints, not only the version label.
2. Back up configuration, profiles, Z offset, custom startup scripts and user files to a PC. A factory reset is recommended for a fresh clean installation only; it does not necessarily restore previously modified SquashFS images.
3. Obtain official Fluidd v1.38.2 as described in the [Quick Start](../QUICK-START.md), upload it as `/usr/data/fluidd-v1.38.2.zip`, and upload the extracted release to `/usr/data/Alliance-K1Max-CFSC-Release-RC5`. Keep 220 MiB free after upload.
4. Verify native CFS-C functions and finish current prints, preloading and calibration.

If permanent startup is already working on your printer, **do not rebuild or rewrite its system image**. Keep the working hook and use the existing-install upgrade procedure. The fresh installer recognizes an existing `patch.sh` and refuses to overwrite it.

## Install WSL and the image tools

Open Windows PowerShell if Ubuntu WSL is not installed:

```powershell
wsl --install -d Ubuntu
```

Complete the supported Windows/Ubuntu installation and first-run account setup. In Ubuntu:

```sh
sudo apt update
sudo apt install squashfs-tools openssh-client python3
```

Keep at least 2 GiB free in Ubuntu's Linux filesystem, plus separate backup storage. SquashFS extraction and repacking belong in the Linux filesystem so permissions, symlinks, owners and metadata are retained.

## Step 1 — Inspect and back up the original system image

Double-click `windows/permanent-boot-hook/Start-BootHook.cmd`.

- Select **1 — Inspect printer**. Enter the current IP, authenticate to the verified SSH device, and review model, boot flag, live mount and image fingerprint.
- Select **2 — Back up active partition and build verified modified image**. This reads the active 300 MiB partition without writing it and verifies the full backup. The builder then inserts the single normal-start hook into the native `apps/etc/init.d/S51user` and repacks with the reviewed SquashFS parameters (LZO, 128 KiB).
- Keep the resulting `deplibs-original.img`, `deplibs-modified.img` and `manifest.json` together in the printed backup folder under `~/K1Max-Boot-Hook-Backups/`. Keep a second copy on separate storage. Option 3 builds locally from an existing full original image but does not establish live-device provenance.

The program checks the actual mount against the recognized boot flag and partition layout. It refuses unknown inputs, duplicate hooks, or changed images.

## Step 2 — Stage and activate the software

On the clean rooted printer, in PuTTY/SSH:

```sh
cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
sh install.sh audit
sh install.sh check --firmware 1.0.0.27 --mode permanent --remote
```

Substitute your verified firmware version; omit `--remote` if browser control is not wanted. After PASS:

```sh
sh install.sh install --firmware 1.0.0.27 --mode permanent --remote
sh install.sh activate
```

This installs the persistent `/usr/data/patch.sh`, the owned autostart marker and the reviewed runtime. Confirm Guppy and Fluidd start manually before switching the boot image. This step does not flash the image.

## Step 3 — Stage the rebuilt SquashFS

Open the Windows builder again, select **4 — Stage a verified image on the printer**, provide the IP and backup workspace from Step 1. The builder confirms the live layout, matching original and rebuilt hashes, and that the installed `patch.sh` is executable and syntax-valid. It uploads the image to a new ordinary file in `/usr/data`, reports the exact target and hashes, then stops.

A staged image is not an active system image. Finish deployment using a separately verified recovery/offline image-write procedure for the exact printer and partition identified in the manifest. The included helper does not perform that last write or reboot for you. The owner's working permanent-root method is confirmed, but a universal flashing procedure for every system layout is not claimed. Do not use a guessed partition or raw-write a mounted filesystem. Keep the original backup available for recovery.

## Step 4 — Verify automatic startup

After deploying the verified hook, power-cycle the printer, without running the Windows passive launcher. Wait for native initialization. On your verified LAN:

- Physical Guppy display and Fluidd at `http://PRINTER-IP:4408/` should return automatically.
- For SSH read-only verification: `cat /usr/data/K1Max-CFSC-Release/boot.log` and `ls -l /usr/data/patch.sh /usr/data/GuppyScreen-CFS-C-FB1-Boot/autostart.enabled`.
- Verify the native CFS connection, sensors and ordinary load/unload in each slot. Verify your own saved profile and offset. If native functions fail, do not keep repeating an installation.
- Once native tests pass, enable extras while idle with `sh install.sh extras --confirm-tested` from the extracted release directory. Optional static IP: `sh install.sh wifi-enable`. For the mirror, use the private access code as described in the [Quick Start](../QUICK-START.md).
- Test another normal power cycle. No PC or external launcher should be required.

## Returning to native startup

While idle, return optional static Wi-Fi to DHCP first and verify the current address. Run:

```sh
sh /usr/data/K1Max-CFSC-Release/disable-and-restore.sh
```

This disables Alliance's owned startup markers and restores the controller mount/display; the boot hook checks those markers on subsequent boots. It does not rewrite the SquashFS or delete saved calibration. To remove the boot hook from the system image itself, use the verified recovery procedure with your original matching backup, not an image from another printer. Remove custom slicer macro calls before separately restoring/disabling macro files.


**RC5.2:** Both startup modes include U22 direct touchscreen updates on a fresh install. Existing exact U22 users do not reinstall. See [Update Center](Update-Center.md) for legacy migration and direct update instructions.
