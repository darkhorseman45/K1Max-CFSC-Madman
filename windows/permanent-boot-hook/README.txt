K1 MAX CFS-C PERSISTENT BOOT-HOOK IMAGE BUILDER
Preparation release — 2026-12-17; documentation updated 2026-12-21

Owner verification
------------------
Tony confirms both passive and permanent rooted startup work correctly on
his K1 Max + CFS-C. This builder covers backup, image preparation and
staging. The actual verified image deployment remains a separate step.
See ../../wiki/Permanent-Root-Installation.md for the full installation
walkthrough and ../../wiki/Passive-Root-Installation.md for the alternative.

Purpose
-------
Automates the exact image preparation approach Tony successfully tested:
back up the active 300 MiB deplibs partition, extract its SquashFS 4.0
filesystem, add the synchronous /usr/data/patch.sh hook to
apps/etc/init.d/S51user and rebuild using LZO compression and a 128 KiB
block size. The hook is only called for the normal start action, not
when services are stopped or reloaded. On the known setup S51user runs
before the native Klipper startup. The existing persistent patch script
is responsible for applying bind mounts promptly and starting network
services in the background. The utility does not install Fluidd, Guppy,
CFS-C modifications, SSH credentials, or the persistent patch script;
those will be components of the separate complete release installer.

Prerequisites
-------------
- K1 Max CFS-C already root-accessible over SSH. It does not gain root
  privileges from an unrooted printer.
- Windows with WSL Ubuntu. If missing, run from Windows PowerShell:
    wsl --install -d Ubuntu
  Complete Linux first-run setup and any required reboot.
- In Ubuntu:
    sudo apt update
    sudo apt install squashfs-tools openssh-client python3
- At least 2 GiB free in Ubuntu's Linux filesystem, plus backup storage.
- Verify the printer's SSH host fingerprint through a trusted channel
  before accepting a new SSH host key. Passwords are requested normally
  by SSH and are not stored in this utility.
- The supported model/partition layout is deliberately narrow: CR-K1 Max
  (or the GS-01 model label mapped to K1 Max in the supplied service script),
  ota:kernel with mounted p7 or ota:kernel2 with mounted p8, read-only
  SquashFS at /usr/deplibs and a 300 MiB partition. The p8 mapping is a
  compatibility assumption and must agree with the actual mount.
- Image flags must match Tony's observed LZO/131072/exportable/compressed
  settings. Unrecognized images are refused, not "converted."

Windows workflow
----------------
1. Extract this ZIP anywhere on the PC. Open Start-BootHook.cmd.
   If PowerShell execution policy blocks it, open an Ubuntu terminal
   and use the CLI below; do not globally weaken execution policy.
2. Choose 1 and enter the printer IP to inspect the live boot layout.
3. Choose 2 for an automatic full backup and modified image build.
   This streams the block device READ ONLY, verifies the full size and
   SHA-256 against the live partition, checks the layout again, and
   performs extraction/repacking inside Ubuntu's Linux filesystem.
4. Option 3 builds an offline image from the original full 300 MiB
   backup saved previously. It deliberately cannot stage an image on an
   unknown printer without live provenance.
5. Option 4 (after the main /usr/data/patch.sh is installed and valid)
   rechecks the printer identity, boot flag, current partition digest,
   source and modified checksums, then uploads the repacked image to a
   new ordinary file in /usr/data. It prints path, target and hashes.
   If a partial staged file exists, review it and remove only that
   ordinary file before retrying.

The program stops after preparation or staging. NO raw partition write
or reboot is performed. A mounted SquashFS partition may still be read
by running services even when the filesystem is read-only. Overwriting
its backing device while the OS is running is not an atomic update;
power loss, storage failure or an incompatible image can make the
printer unbootable. Tony's live-write procedure worked on his unit, but
that alone is not a verified recovery method for other firmware builds.
A separately validated offline/recovery write procedure is required
before fully automating installation for a public release. Do not
overwrite the A/B boot flag, other partition, or bootloader. No recovery
or automatic live-writing claim is made.

Backups
-------
Every build creates a new directory under:
    ~/K1Max-Boot-Hook-Backups/
containing:
  deplibs-original.img  -- full original 300 MiB backup
  deplibs-modified.img  -- rebuilt, verified image
  manifest.json         -- provenance, hashes, sizes, boot mapping
Store the entire backup directory safely, on another drive if possible.
Windows location is printed after a successful build. Never overwrite
the original or delete the only recovery copy. The utility refuses
to modify an already-hooked native S51user.

Direct Ubuntu CLI
-----------------
From the extracted utility directory:
    python3 boot_hook.py probe 192.168.1.100
    python3 boot_hook.py prepare 192.168.1.100
    python3 boot_hook.py local "/mnt/c/Users/YourName/Desktop/deplibs_p7_orig.img"
    python3 boot_hook.py stage 192.168.1.100 /home/yourname/K1Max-Boot-Hook-Backups/<printed-directory>
Optional --port NUMBER for a non-default SSH port.
The image build invokes sudo to retain Linux UIDs/GIDs and metadata.
Do not extract the actual SquashFS filesystem into a Windows NTFS folder.

Validation
----------
The program checks SquashFS superblock flags, reads back the entire
repacked tree, compares all non-hook files and metadata including
ownership, permissions, links, xattrs and timestamps, verifies the
modified hook by content, and runs sh -n. No proprietary firmware is
distributed. The local host tests exercise parser, hook insertion,
idempotence, root script syntax, manifest integrity and tree comparisons.
The owner's successful permanent startup provides real-printer evidence
for the method. The local automated tests cover the preparation tools,
not raw partition flashing or every firmware layout. The builder still
requires exact live-image verification before staging.

Run offline tests:
    python3 -m unittest -v test_boot_hook.py
