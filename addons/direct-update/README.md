# RC5.2 — direct U22 touchscreen updates

The full RC5.2 fresh installer stages the owner-tested U22 English console and
print preview with direct installation enabled. It reconstructs the exact
verified U22 ELF using the existing English-preview file and three verified
.rodata string substitutions. The worker is the tested U22 file, unchanged.
The staged Fluidd and updater patch templates receive the same previously
reviewed English translation suffix. Historical U17 payloads remain for the
legacy upgrade path only.

Existing exact English-preview U17–U21 users may run
`sh install.sh updater-enable` from the extracted release directory over SSH
while idle. Exact U22 users need not run it. The helper generates the standard
three-file transaction locally, verifies exact fingerprints, and leaves all
printer/CFS configuration unchanged. For upgrade/rollback, see the [wiki](../../wiki/Update-Center.md).

The RC5.2 combination has offline staging tests; the owner successfully
completed the U21→U22 direct screen update on the physical K1 Max S11.
