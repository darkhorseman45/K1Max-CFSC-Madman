# Installation modes

[Wiki Home](Home.md) · [Quick Start](../QUICK-START.md)

**Supported target for qualification:** rooted Creality K1 Max with native CFS-C host firmware 1.0.0.26 or 1.0.0.27; the installer requires reviewed hashes and native API state. Firmware labels alone are not proof of compatibility. The stock extruder and DXC have separate calibration requirements. CFS accessory firmware is not the same as printer host firmware.

## Clean installation vs existing installation
A factory reset is recommended only for a clean initial setup, after backup. It removes many old settings and avoids previous conflicting mods, duplicate hooks/services and stale profiles. It cannot guarantee restoration of manually modified system images. If the audit detects an unknown modification, stop. Keep a working current installation and its profiles; use the incremental upgrade procedure.

Copy configuration, calibration files, saved offsets, tip profiles, G-code and existing hook scripts to a PC before proceeding. Obtain Fluidd v1.38.2 from its upstream release (see quick start). Enable root through the printer's supported interface, use its actual LAN address and firmware-provided credentials; do not publish credentials.

## Passive rooted mode (recommended)
Root remains enabled through native firmware, but no SquashFS partition change is made. Install persists data files under /usr/data; activation runs the reviewed bind mounts and user-space startup. Transfer the extracted RC4 directory and Fluidd archive with WinSCP/SFTP. Then, only when fully idle and unloaded:

```sh
cd /usr/data/Alliance-K1Max-CFSC-Release-RC4
sh install.sh audit
sh install.sh check --firmware 1.0.0.27 --mode passive --remote
sh install.sh install --firmware 1.0.0.27 --mode passive --remote
sh install.sh activate
```

Substitute the verified firmware version; omit --remote if the authenticated browser control is unwanted. Once native functions and all four slots have been tested, use `sh install.sh extras --confirm-tested` for the macro pack. Optional static IP: `sh install.sh wifi-enable`. Each prerequisite is documented in [Quick Start](../QUICK-START.md).

After power cycle, enter the current address in `windows/Start-K1Max.cmd` on your Windows PC; it uses SSH and starts the existing installed release. Alternatively:

```sh
ssh root@PRINTER-IP
sh /usr/data/K1Max-CFSC-Release/start-passive.sh
```

The Windows script does not store the root password; authenticate to the verified device. Passive mode does not require a running PC after activation, but needs activation again after each reboot.

## Permanent rooted startup (advanced)
This is persistent **startup**, not an exploit to grant root privileges. A compatible existing native boot hook calls /usr/data/patch.sh before the native Klipper startup. The RC4 installer writes its own bounded hook section to that persistent script, not a firmware image. Existing working customized hooks must be retained; the fresh installer refuses any pre-existing patch.sh, so use the upgrade path instead. For a fresh clean system, use the same audit/check/install sequence with `--mode permanent` in place of passive. Verify manually with activate before testing reboot.

For a previously unmodified system, the included Windows/WSL builder is under [windows/permanent-boot-hook](../windows/permanent-boot-hook/README.txt). From Windows install WSL Ubuntu with `wsl --install -d Ubuntu` if necessary. In Ubuntu install `sudo apt install squashfs-tools openssh-client python3`. Keep original images on a separate drive. Run Start-BootHook.cmd:
1. Probe exact model, boot flag, active mount and partition.
2. Read-only backup and rebuild the matching SquashFS image (LZO, 128 KiB on reviewed image), preserving original permissions and metadata.
3. Option 4 stages the rebuilt image as an ordinary file in /usr/data only after verifying identities and hashes and checking patch.sh.
4. **Activation of a newly staged system image is not automated.** A separate, verified recovery/offline flashing procedure for the exact printer image is still required. Do not overwrite an active mounted system partition with a guessed device or flash procedure. The builder deliberately does not raw-write or reboot. Tony's working pre-existing hook does not establish safety for every firmware.

After a validated permanent hook is installed, cold-boot and wait for all native CFS checks. Verify Guppy, Fluidd, native load/unload, configuration, and status. If startup fails, stock display should remain where possible; do not assume recovery from a bad firmware write.

## Existing U14–U16 and U17
Run `sh install.sh upgrade-check`, then `sh install.sh upgrade`, then `sh install.sh upgrade-status`. Existing U17 requires no screen reinstall. Use `sh install.sh companions` only for matching legacy camera/header installations; separate backups are made. V6 cutter changes have independent exact prerequisites; see [Cutter V6](../docs/CUTTER-GUARD.md). 

## Undo
While idle, return static Wi-Fi to DHCP first (confirm address). Use `sh install.sh upgrade-restore` for compatible incremental GUI; `sh /usr/data/K1Max-CFSC-Release/disable-and-restore.sh` for installed fresh runtime. Remove custom start G-code calls before disabling their macros. Persisted user calibration remains unless explicitly restored with the relevant profile backup. This does not restore a manually flashed SquashFS image.
