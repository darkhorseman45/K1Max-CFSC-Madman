# USB firmware-style installation — Sick Fish Barracuda U26 / R5

## Hardware compatibility — physical S11

**Motherboard compatibility:** Physical **CR4CU220812S11** (2023 K1 Max with native CFS-C and DXC) is the owner-tested hardware. The `CR4CU220812S12` prefix in the native OTA image filename is the firmware package identifier, not proof of a physical S12 board. The reviewed firmware base is `K1MAX_V1.1.0.27.20260703`. Physical S12 boards and other revisions have not been validated by this project; do not assume compatibility. Check the PCB marking and release-specific validation before installing.

## RC5.5 / R6 current instructions

[RC5.5 downloads](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/RC5.5) · [RC5.5 overview](RC5.5.md)

**Owner USB test passed:** native validation, installation, automatic restart into Sick Fish Barracuda, and automatic renaming of the installed USB file to `.installed`. Tested on the owner's already-customized 2023 K1 Max with CFS-C, physical motherboard **CR4CU220812S11**, base **K1MAX_V1.1.0.27.20260703**. Fresh-stock physical provisioning has not been separately tested.

- The R6 builder archive is `Alliance-Barracuda-USB-Installer-Development-R6.zip`, SHA-256 `2f00fff5c0a67c3f409bce0c62462700fc658167fbd3c9989ffaa0742665cd8c`. Its extracted directory intentionally retains the R5 name; the output file is `Alliance-Sick-Fish-Barracuda-RC5.5-S12-R6.candidate`.
- Exact owner-tested image: `CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img`, 224,167,016 bytes, SHA-256 `40976bb1db4332fc2b31e34340c252b40cfeef010b72f8e893f93effe16e1349`. **[Download the exact ready-made R6 image](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.5/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img) · [SHA-256](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.5/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img.sha256).** The R5 image must not be mistaken for it. For independently built images use the build's own manifest and native validation.
- The same native USB instructions apply: back up first; only on the reviewed board and firmware, with an idle printer; copy the verified native filename to the FAT32 USB root; remove all unrelated .img files; accept the native update; do not interrupt power; confirm the installed file is archived and Barracuda starts. No WSL, PuTTY or builder is needed using the ready-made R6 image.
- Existing Barracuda installations are not reprovisioned by first boot. The owner had already installed both R1 fixes before flashing R6. Fresh installs stage U26, R1 handoff and R1 preview automatically; on existing installations use the individual migration instructions in [RC5.5](RC5.5.md), not a factory reset.
- Historical R5 steps below are retained for RC5.4 rollback. Do not use the R5 checksum to validate R6.


[Wiki Home](Home.md) · [Release downloads](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/RC5.4) · [Passive root](Passive-Root-Installation.md) · [Permanent root](Permanent-Root-Installation.md)

**Old hardware never dies. The Madman just modifies it. Remember: STOCK SUCKS!**

## What has been tested

The refreshed RC5.4 R5 USB installer includes U26 from first boot. The owner tested U26 directly on his K1 Max on December 23, 2026. The refreshed USB image is a narrowly scoped offline rebuild of the tested R5 image; a fresh-stock physical installation remains unverified. No updater bootstrap is needed after a successful fresh installation.

On December 22, 2026, the owner verified R5 on his already-customized 2023 K1 Max with CFS-C (physical motherboard CR4CU220812S11; S12 is the native OTA package identifier). The native touchscreen detected the image, accepted the update and rebooted. The automatic completion script renamed the exact installed image to `.installed`; after removing an unrelated old file whose name still ended in `.img`, a subsequent reboot with the USB inserted had **no repeat update prompt** and launched Sick Fish Barracuda automatically. The U25 splash and existing-install migration were also verified physically.

Automatic fresh-stock provisioning has passed offline staging and simulated activation tests, **not a clean-stock physical installation**. The exact R5 kit is a public field-tested release candidate, not certified Creality firmware. Existing validated printers do not need a factory reset or new firmware merely to install U26. No claim that all board revisions, firmware builds, modified extruders or power-loss recovery cases are validated.

## 1. Read before starting

- This USB route is only for the reviewed **2023 K1 Max + native CFS-C/DXC, physical CR4CU220812S11 motherboard, July 3, 2026 firmware base**. Other physical revisions, including S12, have not been validated. The system reports `K1MAX_V1.1.0.27.20260703`. Do not use it for K1, K1C, different mainboards, firmware revisions, or the non-CFS-C firmware.
- Verify the physical motherboard designation printed on the PCB with the printer powered off and unplugged. On an idle printer, record the software-reported board identifier and firmware using read-only SSH: `get_sn_mac.sh board` and `cat /etc/version`. These software identifiers are not substitutes for the physical PCB revision. Root access is already supported by this firmware.
- Make a backup of printer configuration, profiles, macros, networking and recovery data, and keep a known compatible vendor recovery image available offline. The [System Backup panel](System-Backup.md) can help on existing installations; its live archive is not a raw full-disk snapshot and physical restore has not been verified. Do not proceed without a recovery plan.
- Verify the printer is idle and cool, with no paused or recoverable print and no active CFS operations. Clear loaded filament using normal printer controls before a fresh setup. Use reliable power. Never interrupt an active firmware update.
- The R5 kit contains the tested Alliance release payload and upstream Fluidd **v1.38.2** binary distribution; upstream source: <https://github.com/fluidd-core/fluidd/tree/v1.38.2>. GuppyScreen source and custom overlays are included in the software release. The optional R5 builder kit does not contain the proprietary Creality base image; obtain that separately from an authorized Creality source if building. The ready-to-install R5 image on the release page includes the reviewed base with the owner's stated redistribution permission.
- Read the [disclaimer](../DISCLAIMER.md). Use at your own risk; Alliance Electronics accepts no responsibility for bricked, destroyed, mutilated or damaged equipment or data loss, to the extent allowed by law.

## 2. Option A — download the tested image (recommended, no build)

1. [Download **CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img**](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.4/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img) (U26 refresh) and its [SHA-256 checksum](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.4/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img.sha256).
2. Verify the download on Windows PowerShell using `Get-FileHash -Algorithm SHA256 .\CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img` from the download folder, or on Linux using `sha256sum CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img`. The exact expected SHA-256 is:

Use the SHA-256 from the [current image checksum file](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/download/RC5.4/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img.sha256). The original U25 R5 image hash is historical and no longer applies.

3. Copy this file, without renaming it, to the root of a FAT32 USB drive with no other files ending in .img. Verify the hash of the copy as well. Proceed to sections 3–5; skip Option B and all builder-specific commands. WSL, Python and PuTTY are not required for normal USB installation.

**Update Center note:** RC5.4 is the latest full USB/manual release rather than a U-number incremental update. The U26 touchscreen updater recognizes RC5.4 while checking for compatible incremental U-series updates. No bootstrap is required for fresh RC5.4 U26 installs.

## 2B. Option B — build the image on a PC (optional)

Download **Alliance-Barracuda-USB-Installer-Development-R5.zip** from the [RC5.4 release](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/RC5.4). Its SHA-256 is:

```text
b8099dd8429e63c622a69eb561b0ce66aa309b5f60e8ad831cc5fc07b41906da
```

The label "Development" is retained for compatibility. This refreshed R5 builder kit embeds U26; the original July native controls, completion script, and Fluidd archive are unchanged.

You need Windows with Ubuntu WSL (or a Linux PC), Python 3, squashfs-tools, at least 3 GiB free on the Linux filesystem, and the exact stock image:

```text
CR4CU220812S12_ota_X2000E_V1.1.0.27.20260703.img
SHA256: 8a9f4b9ebbf30de501d8bf0dbf6692668d8203d7b9d8e8268df8f49ea3afdd17
```

From Ubuntu WSL (replace YOUR_WINDOWS_USER and the input path as appropriate; do not type the placeholder literally):

```bash
sudo apt install squashfs-tools
cd ~
python3 -m zipfile -e "/mnt/c/Users/YOUR_WINDOWS_USER/Downloads/Alliance-Barracuda-USB-Installer-Development-R5.zip" "$HOME"
cd ~/Alliance-USB-Installer-Development-R5
sudo python3 build.py "/mnt/c/Users/YOUR_WINDOWS_USER/Downloads/CR4CU220812S12_ota_X2000E_V1.1.0.27.20260703.img" --output "$HOME/Alliance-USB-RC53-build-r5"
cat "$HOME/Alliance-USB-RC53-build-r5/manifest.json"
```

The builder must use a new output directory on the Linux filesystem, not a Windows mount. A Windows "(2)" filename suffix is fine if the underlying SHA-256 is exact. If any check fails, stop. Do not modify checksums to make mismatched firmware pass.

The manifest must show the exact input SHA above, six partition records, the original RTOS and kernel hashes unchanged, the new paired rootfs records within the 300 MiB partition limit, and these payload hashes:

```text
release.zip  3db3097b26320e8bf1e83cc06da06b2314568cf9df123fbf621f2bf95231dda5
fluidd.zip   fe57a4a7cd22f6bd9d39922f0f8a5e26475d823bd1e5f0763186391587f49d2d
```

The output is a `.candidate` file, not an automatically approved firmware update. Inspect the manifest first; the native updater must accept the exact image before writing. The candidate hash may vary with local SquashFS build timestamp; use your own manifest, not the owner's hash.

## 3. Prepare USB

Use a known-good FAT32 USB stick, e.g. 32 GB. Keep backups elsewhere. Do not format a stick containing your only backup. **Only one firmware filename ending in .img may be present in its root.** Rename all older firmware images to an extension that is not .img (e.g. `.old.disabled`), or move them out of the root. `.old.img` is still an image and can trigger another update.

Copy the ready-made image (Option A) or the checked candidate (Option B) to the USB root with the native name:

```text
CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img
```

For Option B only, example of copying to a Windows download folder before moving it to the USB stick:

```bash
mkdir -p "/mnt/c/Users/YOUR_WINDOWS_USER/Downloads/Alliance-R5-USB"
cp "$HOME/Alliance-USB-RC53-build-r5/Alliance-Sick-Fish-Barracuda-U26-S12-R5.candidate" "/mnt/c/Users/YOUR_WINDOWS_USER/Downloads/Alliance-R5-USB/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img"
sha256sum "/mnt/c/Users/YOUR_WINDOWS_USER/Downloads/Alliance-R5-USB/"*.img
```

Verify the hash on the actual USB copy matches the published checksum (Option A) or candidate manifest (Option B). For a developer/maintenance test, the native read-only validation can also be run in root SSH after copying the file to /usr/data:

```sh
F=/usr/data/CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222.img
sha256sum "$F"
upgbox -C -f "$F" -A
echo "Validation exit code: $?"
```

Require exit code 0 if using this diagnostic. Native container/CRC acceptance is not a cryptographic signature or guarantee of a successful boot. Do not issue direct flash commands.

## 4. Install from the physical touchscreen

1. If Sick Fish Barracuda is already running, return to the native display while idle using the existing stop-display instruction: `sh /usr/data/GuppyScreen-CFS-C-FB1-Boot/stop-fb1-trial.sh` (does not disable automatic startup). On a stock unit the native screen is already present; no printer SSH is normally needed for native detection and confirmation.
2. Insert the prepared USB stick. Accept the native update prompt only for the reviewed compatible package. Wait through all restarts. Do not remove the stick or power off during the update.
3. On boot, R5 checks the active read-only system image against the exact USB file, then renames that file to `.installed`. It preserves older archives using numbered suffixes, and never deletes the image. Native kernel/RTOS contents and firmware version reporting remain the stock July base.
4. An already-customized printer retains its current persistent software and settings. A stock-compatible device is designed to wait until its native CFS-C/API is ready and idle with empty filament paths, then stage and activate the full release, matching optional modules, and permanent touchscreen startup. It does not manufacture a purge profile, Z offset, tube length, feed length or extruder setting. It performs no automatic homing or calibration.
5. Sick Fish Barracuda displays the original manic barracuda artwork during custom-screen startup and opens Sick Fish Barracuda. The splash is not a replacement bootloader logo. Wait for the ready screen; first-time fresh provisioning can take several minutes.

## 5. Verify completion

- Inspect the stick on the PC **after the update is finished**. The exact installer should now end in `.installed` or `-2.installed`, etc. No older firmware `.img` should remain in the root.
- On the screen check System > Update Center: installed U26 after a fresh install from the refreshed package. Existing installations retain their own installed version; use the Update Center guide for any previously installed U25. Verify the correct hardware configuration and calibrate for your individual machine using the normal panels before printing.
- With the printer idle, reboot once with the USB inserted. There should be no new prompt and the custom screen should start automatically if enabled. This exact R5 scenario passed on the owner's existing printer.
- Reuse an archived image on another identical compatible machine by copying it and restoring the exact native .img name after checking its hash. Do not do this on the just-updated machine.

## Troubleshooting and rollback

If another update prompt appears after successful installation, **cancel it**, then inspect the USB root. A leftover `.old.img` triggers the same scanner. The observed R5 log was:

```text
PASS: installed USB image archived as CR4CU220812S12_ota_X2000E_V1.1.0.27.20261222-2.installed
```

Read-only diagnostics for support (root SSH, optional; no commands are needed for normal successful USB installation):

```sh
cat /tmp/alliance-usb-completion.log
ls -lah /media/creality/sda1/
grep /usr/deplibs /proc/mounts
sha256sum /usr/deplibs/alliance-usb/release.zip
cat /tmp/alliance-usb-first-boot.log
cat /usr/data/alliance-usb-install-state/state
tail -n 60 /usr/data/alliance-usb-install-state/install.log
```

The last two files only exist after an attempted fresh provisioning, not on an already-customized machine. If completion cannot verify the image or USB is absent/read-only, it leaves the file alone; remove the stick after a completed update. A bounded mount wait can add up to about 11 seconds to boot when no eligible USB mount exists. Do not force a second flash or delete a failed transaction marker. If an optional add-on reports an incompatible baseline, retain native behavior and seek support rather than bypassing the check.

For exact U23/U24 software without a firmware change, see [U25 branding migration](Sick-Fish-Barracuda-U25.md). For permanent and passive root alternatives, see [Installation Modes](Installation-Modes.md). Physical partition recovery is a separate vendor recovery procedure; the release does not automatically restore an image or guarantee recovery from a failed flash.
