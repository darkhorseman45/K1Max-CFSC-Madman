# Update Center — direct Sick Fish Barracuda installation

## RC5.5 and the U26 Update Center

RC5.5 is a full software/USB release, **not a U-number incremental touchscreen update**. U26 is unchanged and recognizes full RC release tags while only offering compatible U-series UI transactions. It does not flash firmware or install the native handoff backend. Fresh R6 installs stage U26 directly; no bootstrap is required.

The owner verified the exact U26 worker after R6 boot and confirmed that Check updates worked. An existing installation may still have U25 because USB first boot deliberately does not overwrite it. The U25 worker's private store must be root-owned with mode 0700. If its exact SHA-256 is `5435d6ae8aa762d5f987398d99600941e85d9f3c7806cfeec773126a563d89e1`, the owner-tested restoration procedure uses the exact U26 file embedded in R6 (SHA-256 `4595d6fd66dfeed8a7c4480c9e73afb4ef7a4629106e5a8123f88f8c42b77ea9`) and changes only that worker and its private directory. See [RC5.5](RC5.5.md). Never reinstall an old U25 branding package over a working R1 display. Earlier U-series migrations below are retained as historical instructions.

[Wiki Home](Home.md)

![Historical Update Center preview](../source/barracuda-u17/previews/37-update-center.png)

The crazy brain opens **System > Update Center**. The RC5.2 release contains the
owner-verified U22 updater. The historical illustration shows the old download
label; the current Alliance button reads **Install update**.

**The refreshed RC5.4 manual ZIP and R5 USB installer stage the owner-tested U26 worker on fresh installs. No bootstrap is required.** Existing exact U23/U24 users follow the [U25 local branding migration](Sick-Fish-Barracuda-U25.md); U25 is not the generic three-file online update. The [R5 USB installer](USB-Installation.md) is a separate native firmware flow, never performed by Update Center.

## RC5.4 / U25 — one-time Update Center compatibility fix (U26)

**Historical U25 installs only.** If your Update Center already shows U26, skip this section.

The original U25 worker expects a U-number for GitHub's latest release, so it cannot discover RC5.4. The [U26 compatibility release](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/U26) separates full RC releases from directly compatible U-series updates. RC5.4 remains the latest full distribution.

On an exact U25 installation, while the printer is idle, paste this once into root SSH (PuTTY). The bootstrap verifies the downloaded SHA-256, exact installed worker and unchanged display binary, and backs up the worker. It does not restart the display or change any printer settings.

```sh
python3 -B - <<'PY'
from importlib.machinery import SourceFileLoader
from pathlib import Path
import subprocess
w = SourceFileLoader('updater', '/usr/data/GuppyScreen-CFS-C-FB1-Boot/update-center-tool/update-center.py').load_module()
r = w.release(w.REPO, 'U26')
a = w.asset(r, 'install-rc54-updater.py')
expected = 'f68ea8e47955920aecfac41d0fcc1a8d23b14e4ae4808db4d450bdf6db8c8c33'
if a[1] != expected:
    raise RuntimeError('Checksum mismatch')
p = Path('/usr/data/install-rc54-updater.py')
w.fetch_asset(a, p, print)
if w.sha(p) != expected:
    raise RuntimeError('Checksum mismatch')
subprocess.check_call(['/usr/bin/python3', '-B', str(p)])
PY
```

Now open **System > Update Center > Check updates > Install update (U26)** and confirm. The display and mirror restart; after reconnecting, check again. The panel should show U26 installed and RC5.4 available as the latest complete release, with no compatible incremental update pending. RC firmware images are never automatically installed by this action. Subsequent compatible U-series updates can be installed entirely from the screen.

The refreshed full ZIP and R5 USB image include the exact U26 worker. Tony confirmed U26 is installed and running on his physical K1 Max after six offline tests. The old U25 bootstrap is retained only for previously installed older copies. The rebuilt USB image requires separate physical validation. No cutter, feed, Z offset, purge, Fluidd, network, firmware or other panel changes.

## Install a compatible Guppy update

1. Finish any print and native CFS operation; leave the printer idle.
2. Select **Check updates**. Review installed and available U-numbers. If a
   newer directly compatible release is available, **Install update** is enabled.
3. Select **Install update** in the Alliance Electronics row and confirm.
4. The root-owned worker downloads from the public GitHub repository over HTTPS,
   checks the published asset SHA-256, exact archive layout and current file
   fingerprints, backs up, and atomically replaces the three reviewed UI files.
5. Guppy and its remote mirror restart. A short reconnect is normal. Reopen
   the mirror or page if necessary. Check updates again to see the installed
   version. The U22 version appears in the Update Center; the historical binary
   startup banner may still say U17 because its executable instructions are unchanged.

No PuTTY is needed for subsequent compatible Guppy updates. No unattended
background installation, firmware write, Klipper restart, cutter, feed, Z-offset,
purge-coordinate, network, Fluidd or printer-configuration change is performed
by this UI update action. A full RC archive is not an automatic UI update.

## First installation or existing installation
- **Fresh RC5.2:** the installer stages the exact U22 English-console / layer
  preview build and creates the root-owned private Update Center store with
  mode 0700. No U17/U19/U21 bootstrap or optional U17 display add-on is needed.
- **Already on exact U22:** no reinstall, factory reset, or migration needed.
- **U17–U21 with the exact English-preview build:** download RC5.2, extract and
  upload the RC5-named folder. Run this one-time command from root SSH while idle:

```sh
cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
sh install.sh updater-enable
```

The local migration uses the bundled checked U22 assets, preserves its
existing compatible display and settings, and restarts only Guppy/mirror.
It rejects other binary/helper fingerprints; it will preserve a previous
wrong-owner directory rather than trusting its contents. U17 standard or
English-only users should follow the original English-console and preview
add-on instructions **in that order**, then migrate. Do not run U17 add-ons
on U22. U14–U16 owners may first take the reviewed historical U17 upgrade.
The one-time migration is locally tested; the U19→U20 and corrected U21→U22
workflow was physically verified by the owner.

## Fluidd and printer API
The independent **Update Fluidd** action verifies the upstream archive,
stages the web UI, reapplies Alliance header/mirror/English translation
templates and rolls back on failure. **Repair Fluidd patches** and
**Rollback Fluidd** affect the web UI, not Guppy version rollback. The Creality
native API (NEXUSP) is firmware-managed and is not replaced by upstream Moonraker.

## Troubleshooting
- Check updates again if GitHub briefly advertises a previous release.
- A disabled Install update can mean the exact compatible base is unavailable
  or the release is already installed. Never bypass checks.
- If reconnecting persists, inspect over root SSH while idle:
  `/tmp/guppy-update-center/status.json`,
  `/usr/data/GuppyScreen-CFS-C-FB1-Boot/update-center-tool/update-center/direct-ui-worker.log`,
  and `automatic-ui-transaction.json` in the same directory.
- U21 fixed the old U20 failure in which inherited touchscreen descriptors kept
  the exclusive input grab alive; the worker now closes them before acquiring
  its own lock and uses a separate private log. The owner confirmed U22 installed
  and Guppy/mirror reconnected normally.
- The journal and per-transaction backups support rollback. Do not delete the
  worker lock, blindly power-cycle during installation, or overwrite a later
  manual edit. The CLI recovery path from the extracted archive remains:

```sh
cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
sh install.sh update-check
sh install.sh update
# Explicit rollback if needed, while idle:
sh install.sh update-restore
```

## Maintainers and release publication
Publish a new stable U-number with the exact directly compatible base,
three reviewed files, update-plan.json, asset digest and madman-update.json.
Do not replace a published tag in place. Build a compatible incremental asset:

```sh
python3 tools/make-ui-update.py --old OLD --new NEW --base U22 --tag U23 --out dist/incremental
```

The three-file example is for developer testing only. U23 System Backup requires additional helpers and is installed via the RC5.3 bundled backup migration, not this command. The full RC5.2
archive is a separate prerelease and stays available for manual installation.
No token or credentials are shipped. See [validation](../VALIDATION.md) and
[restart correction source](../updates/direct-restart/README.md).

The RC5.1 native purge-position fix is retained and is a separate explicit
configuration-only operation: [purge-position alignment](../addons/purge-position/README.md).

## U23 System Backup migration

RC5.3 now stages U23 on fresh installations. Exact existing U22 users run `sh install.sh backup-install` from the extracted RC5.3 directory while idle. The previous U22 online update format cannot add the backup helper directory; U23 is deliberately not advertised as an automatic U-number update. Existing U23 owners do not reinstall. See [System Backup](System-Backup.md).
