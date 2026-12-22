# Passive root installation — Windows SSH startup

[Wiki Home](Home.md) · [Compare installation modes](Installation-Modes.md) · [Permanent root installation](Permanent-Root-Installation.md)

**Owner-verified:** Tony reports that passive rooted operation works correctly on his K1 Max + CFS-C. This is a working installation method, not an untested concept. The RC5 package and each supported firmware/extruder combination have their own release-validation status.

## What passive root means

The printer grants root access through its native firmware. The Alliance software lives under `/usr/data`. An SSH startup command activates the reviewed user-space services and bind mounts for the current boot. No SquashFS image or raw flash partition is rewritten. The installed files survive reboot; the startup command must be run again after each power cycle. The Windows PC is not required to stay on after the printer is activated.

## Before installing

1. Confirm your actual printer model, host firmware (1.0.0.26 or 1.0.0.27), and extruder type. Open the printer's supported root-access setting and enable it. Read the supplied root credentials for that firmware. The CFS accessory firmware is a separate version.
2. Back up printer configuration, calibration, Z offset, tip profiles, G-code and existing custom scripts. A factory reset is recommended for a **new clean installation** to eliminate conflicting old mods; it is not needed on a working customized installation. A reset does not necessarily undo a modified system image.
3. Verify stock CFS-C load/unload and all four slots. Finish printing and native preloading before installation.
4. On Windows have SSH (OpenSSH Client), PuTTY or an equivalent terminal, and WinSCP/SFTP available. Confirm the printer's LAN address and SSH identity.
5. Download and extract the RC5.2 archive from the repository's release assets when available. Obtain official Fluidd v1.38.2 separately from [upstream](https://github.com/fluidd-core/fluidd/releases/tag/v1.38.2), or use [Get-Fluidd.ps1](../windows/Get-Fluidd.ps1). Upload its ZIP as `/usr/data/fluidd-v1.38.2.zip` and the extracted release directory to `/usr/data/Alliance-K1Max-CFSC-Release-RC5`. At least 220 MiB free after upload is required.

## One-time installation on a clean rooted printer

SSH into the printer as root. In PuTTY or SSH, run these commands in order, changing the firmware argument to the actual About-screen version:

```sh
cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
sh install.sh audit
sh install.sh check --firmware 1.0.0.27 --mode passive --remote
```

Only after the check passes, run:

```sh
sh install.sh install --firmware 1.0.0.27 --mode passive --remote
sh install.sh activate
```

`--remote` enables authenticated browser control; omit it from both check and install if unwanted. The installer preserves the native firmware and stages the U22 English-preview display with direct updates, native loader, calibration/Tip Lab, and Fluidd integration. Activation may restart Klipper once. If a clean-install check reports an existing installation, use the [incremental upgrade guidance](Installation-Modes.md#existing-u14u16-and-u17) instead of overwriting it.

## Included Windows startup program

- [Start-K1Max.cmd](../windows/Start-K1Max.cmd) — double-clickable launcher.
- [Start-K1Max.ps1](../windows/Start-K1Max.ps1) — PowerShell implementation.
- [start-passive.sh](../runtime/start-passive.sh) — installed printer-side startup script.

Keep the CMD and PS1 together on your Windows PC. After every printer reboot:

1. Wait for the printer to finish normal startup and connect to Wi-Fi/Ethernet.
2. Double-click `windows/Start-K1Max.cmd`.
3. Enter the printer's current IPv4 address.
4. Authenticate over SSH when asked. The launcher does not store the root password.
5. The launcher activates Alliance services and opens Fluidd automatically at `http://PRINTER-IP:4408/`.

Manual alternative from an SSH session:

```sh
sh /usr/data/K1Max-CFSC-Release/start-passive.sh
```

Run it once per boot, not once per print. If the launcher is blocked by Windows policy, use the direct SSH command rather than weakening system-wide policy.

## Verify and personalize

- Check Guppy on the physical 800×480 display and Fluidd on port 4408. For the authenticated mirror, obtain the local key over SSH: `cat /usr/data/GuppyScreen-CFS-C-FB1-Boot/remote-control.key`. Keep it private.
- Verify native CFS-C, all slots, cutter readback and all required sensors. Do not copy another printer's path length or offset.
- After successful tests while idle, use `sh install.sh extras --confirm-tested` from the extracted release directory. If desired, `sh install.sh wifi-enable` enables the optional IP profile manager.
- Follow [Calibration and Tip Lab](Calibration-and-Tip-Lab.md), [Tune](Tune.md) and [Wipe & Purge](Wipe-Purge.md) for actual geometry and saved printer settings.
- Test a cold reboot: native printer services are available first; once you run the Windows launcher, Guppy and Fluidd should return. No PC is required afterward.

## Return to native operation

While idle, return static Wi-Fi to DHCP first if you enabled it and verify the new address. Run:

```sh
sh /usr/data/K1Max-CFSC-Release/disable-and-restore.sh
```

Remove custom slicer macro calls before separately restoring/disabling those macros. This disables the owned startup markers and restores the native controller mount/display without deleting the saved calibration. A passive install does not require a firmware-image rollback.


**RC5.2:** Both startup modes include U22 direct touchscreen updates on a fresh install. Existing exact U22 users do not reinstall. See [Update Center](Update-Center.md) for legacy migration and direct update instructions.
