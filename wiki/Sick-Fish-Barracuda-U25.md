# Sick Fish Barracuda U25 — existing installation

[Wiki Home](Home.md) · [RC5.4 release](https://github.com/darkhorseman45/K1Max-CFSC-Madman/releases/tag/RC5.4) · [USB installation](USB-Installation.md)

The original 800×480 startup artwork appears for approximately 2.2 seconds before the touchscreen home panel. The rebrand covers the touchscreen, Fluidd header and mirror window, while internal filenames, paths, commands and upstream attribution remain unchanged.

For existing exact U23 or U24 installations, use the **Alliance-Sick-Fish-Branding-U25.zip** release asset, not a firmware flash. It is the original owner-verified migration. Extract and transfer its whole folder to /usr/data. Finish all prints and CFS operations first.

```sh
cd /usr/data/Alliance-Sick-Fish-Branding-U25
python3 -B brand.py check
python3 -B brand.py install
```

If the installer reports an unsafe private update directory, verify it is an actual directory, not a symlink; use the exact owner-tested permission repair:

```sh
D=/usr/data/GuppyScreen-CFS-C-FB1-Boot/update-center-tool/update-center
if [ -d "$D" ] && [ ! -L "$D" ]; then
    chown root:root "$D" && chmod 700 "$D"
fi
```

Then rerun the check and install. Fresh RC5.4 and USB R5 stage the private directory correctly. Reload Fluidd/Orca if the old label is cached. If the exact checked baseline is not recognized, stop rather than overriding hashes.

Rollback while idle: `python3 -B brand.py restore` from the migration directory. It uses the transaction backup and verifies file hashes, refusing later unknown edits. No Klipper or hardware configuration changes. This branding migration is local, not a three-file online UI update. Subsequent compatible online updates use [Update Center](Update-Center.md).
