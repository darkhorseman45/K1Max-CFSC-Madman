ALLIANCE ELECTRONICS — U17 HEADER UPGRADE
Serious Engineering. Questionable Mascots.
Already-rooted K1 Max with CFS-C; existing Barracuda U12 through U17 and active Cutter Guard V3.

QUICK START
1. Finish/cancel printing; wait for CFS-C checks and preloading to complete.
   Save/reload any unsaved Tip Lab changes; end any paper test.
   For U12/U13: unload filament from the head, cutter and five-way hub using
   your existing UI, then switch OFF nozzle and bed heaters and let them cool.
   Spools may stay installed. Do not start a printer operation during installation.
2. Extract the zip on your PC. Copy the extracted
   Alliance-Electronics-U17-Header-Upgrade folder to /usr/data using WinSCP.
   source/ contains PC-side source/build materials and can be left on your PC.
   This is an upgrade, not a clean install. Do NOT factory reset.
3. In PuTTY:
      cd /usr/data/Alliance-Electronics-U17-Header-Upgrade
      sh install.sh
   Optional read-only check: sh install.sh check
4. After PASS, Ctrl+F5 Fluidd. Verify the Guppy icon next to the printer
   name, open the existing bottom-right Guppy Screen button, and navigate
   the panels on both screen and mirror.

WHAT CHANGES
- Latest already-built, unchanged U17 Guppy binary: Alliance Electronics
  credit/slogan, six sidebar mascots, grouped Home / Filament / Tune /
  Macros / Console / System, prior CFS-C colors, spool setup, change
  filament, Tip Lab, path calibration, cutter controls, wipe/purge, dryer
  monitor, Z offset, touch/mouse and Update Center.
- Exact U12/U13 installations automatically take the U14 transition first:
  Tip Lab backend v3, one Klipper host restart and native CFS-C boot checks.
  Wait up to ten minutes for native services. U14+ skips this transition.
- Exact U14/U15/U16 installations install U17 directly; only the Guppy
  display and mirror restart. Existing U17 gets just the header patch.
- Header uses original mascot artwork and the existing dynamic
  .toolbar-title > .printer-title > a selector verified in Fluidd
  v1.38.2 upstream AppBar.vue. The image sits immediately after the name;
  names can change freely. Long names truncate in the available title area;
  mobile mascot is smaller. CSS :has() gates the move; on unrecognized
  layouts or older browsers the mascot stays on the mirror button.
- Same additive stylesheet block in live Fluidd and the Update Center
  canonical patch. No changes to HTML, Vue bundles, JavaScript, network,
  name setting, web authentication, mirror key or browser input.
- Existing Cutter Guard V3 and calibration are not replaced. Active V3
  and idle/clear latch are required; addon SHA256 is verified unchanged
  before and after operations. Klipper host restart on U12/U13 resets
  ephemeral guard counters (collect logs first if you need them).
- No box.cfg, native box_control.pyc, spool data, saved Z offset, macro
  files, form_tip.json, or startup modifications.

STATUS / RECOVERY
  sh install.sh status
If an installer reports STOP, preserve the error and do not force it.
No unsupported versions or manually modified binary/helper combinations
are accepted. The original installers verify their exact reviewed hashes.
U14 and U17 installers retain backups in active Guppy folder:
  madman-barracuda-u14-backup/
  alliance-barracuda-u17-backup/
For an interrupted install with exact U14/U17 files and ready printer,
the component installer supports "finish". See source/u14/README.txt
and source/u17/README.txt for their checks and restores. Only undo U14
after restoring U17 to U14 and confirming the printer is cold/unloaded.
These component restores do not remove the header; to restore just the
original Fluidd header stylesheet:
  sh install.sh restore-header
Then Ctrl+F5 Fluidd. Header backups are the CSS files with suffix
.before-alliance-header-v1; they are byte-for-byte originals.

TESTING
The original U14/U17 payloads are unmodified, with supplied manifests.
Local mocked tests used actual versioned binaries/installers and verified
all six paths, repeat install, expected restart count, unchanged guard,
native driver and mirror key, busy refusal, header backup/restore and
write-failure rollback. No actual printer was connected for this test.
Fluidd v1.38.2 AppBar.vue source was reviewed. Browser fixture included;
local Chromium executable was unavailable, so rendered layout and
actual physical operation still need checking on Tony's printer.
Upstream header source:
https://github.com/fluidd-core/fluidd/blob/v1.38.2/src/components/layout/AppBar.vue

SOURCE
PC-side Guppy base source archive, U14/U17 source overlays, original build
scripts, license, and release notes are in source/. No build needed on
the printer. Existing cross-compiled binaries are in payload/.
