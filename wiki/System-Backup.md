# Alliance Electronics — U23 System Backup
**For the tested K1 Max S11 2023 CFS-C partition map and exact U22 GUI build.**
Standalone USB backup creation and verification passed on Tony's printer
(621.7 MiB; two changed-file warnings, zero omitted special files).
U23's touchscreen wiring and encrypted web export passed local software tests.
U23 installed and the owner confirmed USB backup creation with zero warnings and Fluidd export. RC5.3 includes these exact files. Nothing here writes a physical partition.

## Install from U22
Extract the RC5.3 ZIP. Copy the complete `Alliance-K1Max-CFSC-Release-RC5` directory to /usr/data/ using WinSCP, then from root PuTTY while idle:

    cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
    sh install.sh backup-install

The installer validates the exact U22 hashes, stages the backup worker, then uses
the existing U22 GUI-only transaction engine to replace three UI files.
It restarts Guppy only; no Klipper restart, CFS-C, firmware, memory tuning,
root-mode, camera, network or printer configuration changes.

## Guppy > System > System Backup
1. Open the hard drive mascot tile. USB and internal storage show free space.
2. Choose USB or internal storage, then Create encrypted backup.
3. Close any remote Guppy mirrors and use the physical screen for password entry.
   Choose and confirm a strong unique password (12+ characters). Retain it offline.
4. Wait for Backup verified and 100%. Do not start a print, unplug the USB,
   restart Guppy, or power off during a backup. The backend stops if printer/mount/
   available-memory checks fail. The memory thresholds match the successful trial.
5. The history lists completed candidates and live-capture warning counts.
   The selected entry's manifest and encrypted segments will be checked again
   against the password and hashes when exporting.
6. Check for your existing verified USB backup in the history before making a
   new one. Press Refresh if inserting a USB stick after opening the panel.

## Download from WinSCP or Fluidd
WinSCP: enable hidden files and copy the entire completed directory from
`/usr/data/.alliance-backups/` (internal) or the USB mount's
`.alliance-backups/` (on Tony's machine /media/creality/sda1).
The original backup remains intact.

Fluidd: select the backup in the history list, tap Export selected backup for
Fluidd, and enter the matching password. After completion, visit
http://PRINTER-IP:4408/alliance-backups/index.html (substitute your printer IP).
Download **all** the files in the named backup. This is a separate page served
by the existing Fluidd web server, not a new entry in its native Configuration
list. No nginx patch is needed. Only explicitly exported encrypted segments plus
their manifest are web-accessible; these copies occupy internal storage.
The manifest contains layout, size, name and timestamp metadata, not the contents
of printer files. Anyone with LAN access to the existing HTTP server may fetch
the exported encrypted copies. Use a strong password; keep the printer off
untrusted networks. The export does not decrypt the backup or change the original.

## Verify/decrypt on PC
Copy `addons/system-backup/backup-tool/recover.py`, `archive_verify.py`, and `secure_stream.py`
to your PC. In that folder (Windows PowerShell):

    py -m pip install cryptography
    py recover.py verify "C:\Backups\backup-YYYYMMDD-HHMMSS-XXXXXXXX"
    py recover.py extract "C:\Backups\backup-YYYYMMDD-HHMMSS-XXXXXXXX" --output "C:\Backups\decrypted"

Use python3 instead of py on Linux. The extraction target must be a new empty
directory (not an actual block device). Keep decrypted data private.
The password cannot be recovered by the utility.

## What this backup includes
- Raw p1–p9, boot0/1, eMMC gaps (partition table included).
- Live file-level /usr/data archive, excluding backup folders (including
  exported copies), nested mounts, runtime/special files, raw p10 and RPMB.
- Split compressed encrypted parts, per-part and decompressed hashes,
  authenticated manifest. AES-256-GCM, PBKDF2-HMAC-SHA256 (600,000 iterations).
- No extended attributes/ACLs. Not an atomic snapshot of mounted p10.
  Exact whole-disk/p10 imaging requires a separate offline recovery system;
  no physical restore or offline imager is part of this trial.
- The first real backup had two changed files during capture; their names were
  not recorded. Its content verification passed. Physical recovery remains
  untested.

## Roll back only the Guppy trial if needed
While idle, from PuTTY:

    cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
    sh install.sh backup-restore

This restores U22's three GUI files using the U23 transaction journal. It keeps
the backup helper and all created backup/export data intact; the old GUI does
not offer the panel. It will not touch print configuration or firmware.
U23 requires the one-time bundled manual migration from U22, because the existing online updater supports three GUI files only. Fresh RC5.3 includes the helpers. The rollback command applies to the U22→U23 migration only; a fresh installation has no U22 transaction to restore.
