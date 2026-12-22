# U18 — version-only updater field test

This **test-channel** stable U-number release exists to exercise the installed
U17 updater's real GitHub discovery, HTTPS download, digest validation, backup,
Guppy restart, and rollback. The updater only sees stable U-number releases,
so GitHub must mark U18 as a regular release; this is not a general production
upgrade. It is **only** intended for the owner's exact English-preview U17
baseline. Other U17 configurations must not install it; the transaction checks
all three exact old hashes before making any writes.

The framebuffer binary and its checksum are identical byte-for-byte. The only
payload change is the Update Center helper's VERSION='U17' to VERSION='U18'.
The Update Center will show U18; the unchanged physical screen build/startup
log may still identify U17. No Klipper, CFS-C, printer config, cutter, retract,
network or Fluidd change. Original RC5/RC5.1 releases remain unchanged.

## Owner test (finish printing first)

1. System > Update Center > Check for updates: Alliance should show U18.
   Select the Alliance Download update action. This is download/verification
   only; it does not install, and does not affect printer motion.
2. Use the already-published RC5.1 transactional updater while idle. From the
   extracted RC5 package folder on the printer:

       sh install.sh update-check
       sh install.sh update

   The direct update checks the exact old hashes, downloads and verifies the
   package if necessary, backs up the three files, restarts only Guppy and
   verifies the new hashes. Check the Update Center installed label U18.
3. Optional rollback test:

       sh install.sh update-restore

   Verify installed U17 again. This restores exactly the saved baseline; no
   firmware restart is required. Avoid applying simultaneous GUI updates.

If the package/transaction does not match your installed baseline, it stops.
Do not force it. This test release does not replace the RC5.1 full distribution.

## Exact old hashes
- guppyscreen: 51ca30604cd477d25a3504ca440c06826b58b4f6fccdd90c89a6241c4f98a6c1
- binary.sha256: 2db3c7b66c7faeeabd6472999b934638e796f2d170b62bc7f71ed3aa58eeb6ef
- update-center.py: 3904b6cf4526d8a50442aff6b4196dabb866b7199760cc4741a8e397f5c3d9a0

The real release asset is tested against temporary files using the RC5.1
transaction validator and transaction/restore functions with mocked GUI lifecycle;
hardware verification awaits the owner's test.
