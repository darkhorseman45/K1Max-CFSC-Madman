# U21 restart correction / U22 direct installation test

The owner test exposed a descriptor inheritance problem: Guppy's
`posix_spawn` passed its exclusively grabbed `/dev/input/event0` descriptor
into the Python updater. Stopping Guppy did not release the grab while the
updater was alive. Starting Guppy failed, and the legacy shell startup
script's diagnostic `cat trial-console.log` wrote back into its own inherited
output file.

U21 corrects only the worker used by the Alliance update action:
- closes inherited file descriptors before opening its own lock;
- creates an independent session before the update;
- redirects standard input to /dev/null and output to a bounded-per-operation
  root-private direct-ui-worker.log, instead of the display log.

The source workflow is unchanged for Fluidd and the native API. No printer
configuration, Guppy binary, checksum, startup shell script, CFS-C, or Klipper
changes. U21 bootstrap supports the exact U19/U20 English-preview build
with a completed installed/restored transaction. After download verification,
it replaces only the helper and saves its previous bytes. No Guppy restart
is needed for U21 because the panel spawns its helper fresh for every action.

U22 is a version-marker-only direct install test. On the U21 build, use
Check updates, then Install update and confirm. Guppy and the mirror
should reconnect after the existing restart scripts finish. Check updates again
for U22. If the restart fails, inspect direct-ui-worker.log and the persistent
automatic-ui-transaction.json. Do not remove the worker lock file or blindly
reboot while an update is active.

The build runs an actual subprocess test with an inherited descriptor and
independent stdout/stderr, plus the U22 transaction and rollback with mocked
display stop/start. Physical restart validation remains pending.
