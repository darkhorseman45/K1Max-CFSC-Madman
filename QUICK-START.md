# Alliance Electronics RC5.4 — QUICK START

## RC5.5 quick start

See [RC5.5 instructions](wiki/RC5.5.md) for new installs, existing-install migration, exact hashes and the R6 USB route. The historical steps below refer to earlier versions; do not downgrade a working R1/U26 installation.


## Choose your route first

- **USB firmware-style R5:** [USB installation instructions](wiki/USB-Installation.md), physical CR4CU220812S11 (2023 K1 Max + CFS-C/DXC) on exact July firmware base `K1MAX_V1.1.0.27.20260703` only. The S12 OTA filename prefix is not the physical motherboard revision. Physical S12 boards are unverified. Existing modified printer hardware test passed; clean-stock first boot remains unverified.
- **Existing exact U23/U24:** [U25 branding-only migration](wiki/Sick-Fish-Barracuda-U25.md). No reflash or Klipper restart.
- **New manual RC5.4:** follow the passive/permanent guides; the current fresh installer includes U26 (no updater bootstrap required), U23 backup, and earlier mandatory stages. Keep all individual hardware settings. Instructions below for earlier releases are historical migrations, not instructions to downgrade U26.

## Existing U22: add System Backup (U23)

Extract RC5.3 and transfer the usual RC5 folder to /usr/data with WinSCP. While idle:

    cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
    sh install.sh backup-status
    sh install.sh backup-install

Open System > System Backup. An exact U23 install is a no-op. This stages the required helper files as well as the GUI, so the old U22 online updater is not used for this one migration. Older reviewed U17–U21 users must first migrate to U22 as below. See [System Backup](wiki/System-Backup.md).

## Existing RC5: direct update migration
Already on exact U22? **Do not reinstall**. The physical U22 install is the same GUI build as the fresh package. Otherwise, for exact U17–U21 English-preview builds, extract RC5.2, transfer its RC5-named folder to /usr/data, finish any print, then:

    cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
    sh install.sh updater-enable

Afterward use **System > Update Center > Check updates > Install update**; Guppy restarts itself. For older variants, see the [Update Center wiki](wiki/Update-Center.md). Do not install optional U17 display add-ons over U22.

## Existing RC5 / U17: retained purge-position hotfix
Do not reinstall. Extract the RC5.2 ZIP (folder name remains Alliance-K1Max-CFSC-Release-RC5), transfer to /usr/data, finish any print, and verify/save your own Prime / Purge profile. Use the [purge-position helper](addons/purge-position/README.md) to preview the X/Y change, align its two native config locations and then restart Klipper while idle. Existing corrected systems are a no-op. The normal GUI-only updater does not edit printer configuration.

    cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
    sh install.sh purge-position-check
    sh install.sh purge-position

If the helper reports a change, run RESTART in Fluidd once while idle. Confirm the parking position and native tool changes under supervision.

## Already running U14, U15 or U16? Upgrade only.
Finish the print and any CFS checks, save/discard tip edits and finish the Z test.
Do not factory reset a known working custom installation. Transfer the release
directory to /usr/data (or just install.sh plus upgrade/ for an existing unit).
Run:

    cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
    sh install.sh upgrade-check
    sh install.sh upgrade
    sh install.sh upgrade-status

U17 restarts the GUI/mirror only. It verifies exact old binary/helper pairs
and Tip Lab v3; no cutter guard or config edits. Refresh Fluidd. Restore while
idle via sh install.sh upgrade-restore. A mixed activation is a diagnostic
stop; do not delete its backup or blindly rerun. The existing user's
Native double cut is independent of this action. No firmware restart required.

## Fresh installation (RC5.3 release candidate)

See [Recommended hardware & upgrades](wiki/Recommended-Hardware.md) for the owner's optional CFS-C hardware list and Amazon links. Verify fitment for your own machine; the upgrades are not mandatory software prerequisites.

Choose one complete, owner-verified startup method: [Passive root](wiki/Passive-Root-Installation.md) or [Permanent root](wiki/Permanent-Root-Installation.md). Both include their respective Windows tools. The following abbreviated steps use passive mode; the permanent guide has its own full command sequence.

1. **Back up first.** Copy printer configuration, calibration, offsets, user
   files, slicer profiles and any prior custom hooks to a PC. Factory reset
   can erase saved settings. For a *new* install, factory-reset from the stock
   UI, complete native first-use calibration and reconnect Wi-Fi. The clean
   baseline avoids conflicting bytecode, old feed values, duplicate services,
   hooks and macros. A factory reset does not necessarily remove modified
   SquashFS or root-owned files. The audit must not show conflicting installs.
   If it does, stop and use the validated native recovery procedure for that unit.
2. Verify native CFS-C on the stock display with known filament, all four slots,
   and ordinary load/unload. Finish idle, cool and fully unloaded. Confirm the
   K1 Max model, actual extruder (DXC or Creality stock), and About-screen host
   firmware: target 1.0.0.26 or 1.0.0.27. CFS accessory version is separate.
3. Enable root via the supported firmware option and note its actual IP.
   On the trusted LAN use WinSCP and PuTTY/SSH (port 22, root). Use the root credentials displayed by or documented for your particular firmware;
   do not assume a universal password. Do not share passwords or expose SSH or Fluidd
   publicly; confirm SSH host identity before accepting a host key.
4. Download the official Fluidd v1.38.2 fluidd.zip from
   https://github.com/fluidd-core/fluidd/releases/tag/v1.38.2
   or use windows/Get-Fluidd.ps1. Rename to fluidd-v1.38.2.zip and upload
   to /usr/data. Fluidd is not bundled in this distribution.
5. Extract this release and upload its folder to /usr/data.
   At least 220 MiB free *after upload* is required by the fresh preflight.
   From SSH (substitute the actual host firmware label):

    cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
    sh install.sh audit
    sh install.sh check --firmware 1.0.0.27 --mode passive --remote

   If STOP, do not bypass. Check native fingerprint, CFS idle/preload,
   filament sensors, root, storage and the previous installation.
6. Once PASS:

    sh install.sh install --firmware 1.0.0.27 --mode passive --remote
    sh install.sh activate

   This stages the U23 backup-enabled English-preview display and direct update helper, native loader, calibration and Tip Lab v3,
   helper files and official Fluidd integration; then starts them. The native
   Klipper service may restart once to bind our reviewed loader. No heater,
   axis, cutter or filament move is initiated by installation. Passive mode
   is recommended; repeat sh /usr/data/K1Max-CFSC-Release/start-passive.sh
   after reboot, or use windows/Start-K1Max.cmd. For --mode permanent, see
   the permanent hook builder's README; it prepares/stages an image only.
7. Open http://PRINTER-IP:4408/. Select Guppy Screen, and enter the local key:

    cat /usr/data/GuppyScreen-CFS-C-FB1-Boot/remote-control.key

   The browser remembers it. Keep it private. --remote is explicit consent
   to enable the authenticated control mirror. Verify both display inputs,
   contrast, six mascot tabs and color metadata. Supervise all motions.
8. After successful native load/unload tests and fully idle, enable extras:

    cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
    sh install.sh extras --confirm-tested

   The macro pack checks actual active native commands and audited geometry.
   It adds the one include, all 105 visible macros including wipe/purge, and
   restarts Klipper once. It verifies the wipe/purge schema and then arranges
   Fluidd macro categories. If Fluidd macro settings have not initialized,
   open Fluidd and allow it to initialize, then check/apply the organizer
   separately. Do not repeat the config install or erase saved settings.
9. Optional static Wi-Fi management after Wi-Fi is associated and idle:

    sh install.sh wifi-enable

   The initial DHCP lease is unchanged. Use System > Wi-Fi > IP configuration,
   test a LAN-appropriate reserved address, gateway, netmask and DNS, verify
   connection, then save. Keep the physical panel available: applying a new
   IP may disconnect your current browser/SSH. No guessed subnet or address.
   Only one recognized native WLAN DHCP client is allowed; do not kill
   processes indiscriminately. Ethernet is not reconfigured.
10. Configure your actual extruder and run supervised path calibration
    (Filament > Path Calibration), using the measurement wheel and both
    sensors. Review candidate results and confirm native load/unload on every
    slot. Do not reuse another printer's 6 mm feed, 37 mm length or profile.
    Native double cut and the 4 mm stage-7 override are included in RC5. Do not install the historic cutter guards.
11. Tune > Z Offset: run the supervised paper test, save offset and use
    KMAX_Z_OFFSET_APPLY after native START_PRINT, tool selection and safe Z
    lift, before prime line. Filament > Wipe & Purge: save and preview your
    own geometry, wipe count/speed and purge length. Add start-G-code macro
    calls ONLY after verification with the installed wiper. Never assume
    somebody else's coordinates represent your rubber or safe travel.
    After saving and verifying the prime-line start, use the RC5.1 purge-position
    check/install commands above if that point is suitable for native CFS purge
    parking on every tool change; restart while idle. This is not an automatic
    change whenever a profile is edited.
12. Start with a supervised first-layer test and short multicolor test.
    Stop on grinding, sensor disagreement, or a cutter error. Verify
    persistence after restart. No unattended jam or fault testing.

## Recovery
Existing U14–U16: sh install.sh upgrade-restore (idle). Fresh:
return Wi-Fi to DHCP and confirm the address first; unload and remain idle.

    sh /usr/data/K1Max-CFSC-Release/disable-and-restore.sh

This disables owned startup markers, restores the native mount and display,
and retains calibration and macro files. Macros need their own rollback;
remove the corresponding calls from slicer G-code before disabling.
In a halted state consult the technical manual and restore only the owned
hooks/backup; do not intentionally move hardware, bypass sensor faults
or perform blind firmware writes.

## RC5 existing companions and updates

See [Installation Modes](wiki/Installation-Modes.md), [Update Center](wiki/Update-Center.md), and [Cutter V6](docs/CUTTER-GUARD.md). RC5 includes the final header button and on-demand camera as separate, exact-baseline legacy upgrades. On a fresh system the packaged on-demand daemon is provided but native camera ownership is preserved; the installer does not seize /dev/video0.

**Legacy U17 English diagnostics only:** Fresh RC5.2 includes these; on a legacy RC5 install while idle,
see [English CFS-C Console](addons/english-console/README.md). This optional
add-on is identical for passive and permanent root; no firmware changes are
required.


## Final RC5 companion updates
**Existing tested U17 installation:** do not reinstall or factory reset. Make the memory fix permanent first using `sh install.sh memory-install` if using the existing permanent-root patch.sh. Use `sh install.sh memory-status` to verify. On a fresh RC5 install the startup scripts handle this automatically.

For legacy calibration installs only, `addons/post-feed/README.md` documents the exact-baseline 4 mm migration (requires your own stock native copy if currently on 6 mm); then `python3 addons/double-cut/Alliance-CFSC-Double-Cut.py install` installs the second cut when the reviewed legacy loader is present. Skip if already installed. Fresh RC5 includes these source changes; do not stack old guards. Restart Klipper once while idle after a backend change.

For legacy U17 only, install the English addon before installing the display preview. Fresh RC5.2 already includes both. Then run `sh addons/print-preview/install-preview.sh install` while idle and use `status` to verify. Both standard and English binaries retain the existing U17 version. See the component README. Follow the U22 migration afterward.

Automatic power-loss recovery V2: on an established permanent-root installation with reviewed firmware, run `python3 addons/power-loss/Alliance-PLR-Automatic-V2.py install` and restart Klipper while idle. See the recovery wiki for the physical assumptions. Passive startup does not apply PLR unless its bind hook is run at each connection; native recovery otherwise remains unchanged.

[Use at your own risk](DISCLAIMER.md). Owner field evidence: 2023 K1 Max S11; see [validation](VALIDATION.md).
