# Alliance Electronics — direct touchscreen update trial (U19/U20)

The previous `Download update` action staged the package without installing it.
U19 changes this to `Install update` and uses the existing reviewed UI-only
transaction engine directly after touchscreen confirmation.

## One-time bootstrap (U17 or U18 English-preview owner build only)

Finish the print and keep the printer idle. The original U17/U18 worker cannot
install itself from Guppy, so a one-time SSH bootstrap is necessary. From the
published U19-bootstrap release, download install-u19.py, verify the SHA-256
reported for that asset, then run it as root with `/usr/bin/python3 -B install-u19.py`.
It selects the matching U17 or U18 baseline, downloads the corresponding
checksum-verified ZIP through the existing GitHub helper, and installs U19.
The local Update Center must have its root-owned private directory (0700).

## Direct update test

1. Open Guppy System > Update Center.
2. Choose Check updates.
3. Alliance Electronics should report Installed U19 / Available U20.
4. Choose Install update and confirm. The worker downloads and verifies the
   exact compatible package, stores backups, stops only Guppy/mirror, replaces
   the three files atomically per file, and restarts Guppy. Reopen the remote
   screen if it disconnects. Choose Check updates: Installed U20 / Available U20.
5. U20 is a version-marker-only test. No new print, CFS-C, Wi-Fi, calibration,
   Fluidd, API, recovery, or configuration behavior is introduced.

Only `guppyscreen`, `binary.sha256`, and
`update-center-tool/update-center.py` are targeted. U19 uses the exact English
preview binary, changing three verified NUL-terminated strings in its .rodata
section (the button label, title, and confirmation text). No machine instructions
are changed. The equivalent source change is documented in this build script.
U20 uses the same U19 binary and a worker version marker change only.

Exact previous and new SHA-256 hashes, release asset digest, ZIP layout and idle
checks are enforced; no downloaded shell script or installer is executed.
The process is detached before stopping Guppy. A persistent transaction
journal and backup permit rollback. If interrupted, use the existing RC5.1
runtime/auto-update.py restore command while idle. Do not manually combine
different builds. No automatic application of firmware or full RC bundles.

The local build exercises both exact bootstrap baselines, the same worker
action invoked by the touchscreen, and restoration using simulated display
start/stop. Physical touchscreen restart is pending owner validation.
This test branch is separate from the public RC5.1 full installer; unsupported
baselines are refused. For an update to a different base, publish a matching
reviewed incremental package.
