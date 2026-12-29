# Installation modes — choose one

[Wiki Home](Home.md) · [Quick Start](../QUICK-START.md)

**Both root/startup methods work on the owner's K1 Max + CFS-C.** Tony has confirmed successful passive rooted operation and permanent rooted startup. Both depend on the native firmware's supported root-access option. The difference is how the installed software starts after a reboot.

| | Passive root | Permanent root |
|---|---|---|
| Full instructions | [Passive Root Installation](Passive-Root-Installation.md) | [Permanent Root Installation](Permanent-Root-Installation.md) |
| Included Windows program | [Start-K1Max.cmd](../windows/Start-K1Max.cmd) | [Start-BootHook.cmd](../windows/permanent-boot-hook/Start-BootHook.cmd) |
| Printer system image | Unchanged | Reviewed SquashFS boot hook |
| After power cycle | Run SSH launcher once | Starts automatically |
| PC needed during print | No | No |
| Returning to native operation | Disable owned runtime | Disable owned runtime; original image restoration is separate |
| Owner evidence | Working | Working |

**Third option — native USB R5:** [USB Installation](USB-Installation.md) for the reviewed physical CR4CU220812S11 motherboard on exact July CFS-C firmware base `K1MAX_V1.1.0.27.20260703`. S12 in the OTA filename identifies the firmware package, not the physical board; physical S12 is unverified. Native update and permanent startup passed on the owner’s existing printer; a clean-stock first boot still needs field validation. No printer PuTTY is normally required for native USB installation once the PC image is prepared.

Choose passive if you want to leave the system image untouched. Choose permanent if you want startup without a PC. The Windows/WSL permanent helper performs backup, preparation and staging; image deployment itself remains a separate verified recovery/offline step.

## Compatibility and backups

Rooted K1 Max + native CFS-C host firmware 1.0.0.26 or 1.0.0.27 are the target versions. The installer checks exact native API state and driver hashes; label alone is not proof of compatibility. Stock and DXC extruders have different calibration requirements. A factory reset is recommended for a clean initial setup after backing up, not for an existing working customized installation. Read the appropriate guide before running installer commands.

## Existing U14–U16 and U17

Run `sh install.sh upgrade-check`, then `sh install.sh upgrade`, then `sh install.sh upgrade-status` while idle. Existing U17 requires no screen reinstall. Use `sh install.sh companions` only for matching legacy camera/header installations; it creates separate backups. Preserve existing working root hooks, profiles, offsets and calibration. The native double cut is described in [Memory and Cutter](Memory-and-Cutter.md); old cutter guards are historical only.

## Release validation

Owner verification of both startup modes is separate from RC5 multicolor reliability and component testing. See [validation](../VALIDATION.md) for the current field-test record.


**RC5.2:** Both startup modes include U22 direct touchscreen updates on a fresh install. Existing exact U22 users do not reinstall. See [Update Center](Update-Center.md) for legacy migration and direct update instructions.
