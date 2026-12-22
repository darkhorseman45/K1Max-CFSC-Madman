# Alliance Electronics Barracuda RC5/U17 technical manual

**Serious Engineering. Questionable Mascots.**
This is a test candidate. See QUICK-START.md for actions and docs/CUTTER-GUARD.md
for the guard's reviewed scope. The previous detailed technical manual is
included unchanged at docs/RC2-Technical-Manual-historical.md; it explains
the foundational architecture and original 99 macros, but use RC5 steps.

## Current architecture and preservation
The K1 Max embedded MIPS/Linux host continues to run native Nexusp, Solusp,
Klipper, CFS-C and vendor CAN logic. GuppyScreen replaces only the graphical
owner of fb1 while keeping 800x480 32-bit BGRA output and input/event0.
A bounded display wrapper suspends the stock vectorp UI and resumes it when
Guppy exits. Native controller logic is not replaced with generic Klipper.
The fresh installer reads a fingerprinted native controller, makes a local
copy, and stages a small loader binding at startup. The loader imports native
bytecode from the printer itself, then attaches the measured-path addon and
Tip Lab v3. Native firmware is not included; known hash and Python ABI are
checked. Fresh install doesn't assume an extruder or change box.cfg, tips,
offset or native distances. Passive activation uses a temporary bind mount;
permanent option stages a boot hook separately. System data and config are
backed up; no automatic flash.

U17 changes the presentation only relative to U16: 6 original cartoon images
in LVGL BGR-alpha resource data, each 46x46, 50,784 bytes total. The original
tab button matrix remains the sole navigation input target. Draw callbacks
place the art above a centered label and preserve checked/pressed colors,
border, disabled opacity and index. Text-only fallback if the dimensions do
not fit. No panel action changes. The same pixels are served to the Fluidd
mirror, so physical and browser control look identical. Original barracuda
and slogan retained. Source in source/barracuda-u17, PNG art and actual LVGL
renders included. Build on PC, not printer. The updater version becomes U17;
existing repository identifiers intentionally unchanged.

## Feature and modification index
| Area | Implementation and behavior |
|---|---|
| Native display | fb1 geometry checks, refresh, old GUI ownership, sleep protection and fallback resume; device and screen dimensions are not guessed. |
| Touch and mirror | Separate stored physical and remote pointer alignment maps; target test; authenticated loopback mirror service through Fluidd nginx. No added pointer targets for sidebar. |
| Presentation | Dark background, temperature graph and brighter borders, every actionable tile outlined, recognizable characters, highlighted six-tab sidebar and print-status borders. |
| CFS slots/colors | Native color/material metadata; spool setup with colors and IDs; RFID restrictions retained. Guppy calls native BOX commands rather than rewriting CFS firmware. |
| Filament change | Native load/unload, independent cutter and extruder sensor acknowledgments, manual extrude/retract with normal state checks. Idle or native paused-print flow; never auto-resume a paused job. |
| Calibration | Read measuring-wheel travel and dual sensor transitions using verified native load/unload; repeated trials reject implausible movement. Save measured path/profile and bounded post-feed; only associated config values adjusted after successful trials. |
| Tip Lab v3 | Editable material profile, configurable test purge, native tip-form and unload, save tested/reviewed profile with backup and cooldown verification. Do not test without correct material, temperature and clear path. |
| Cutter Simple V6 | Separately fingerprinted legacy add-on; native movement sequence, endpoint readback, and operator-initiated paused-load recovery. No generic stock compatibility claim. |
| Z-offset | Paper test, physical small Z movement, persistent save_variables; KMAX_Z_OFFSET_APPLY restores known saved offset after native mesh/setup. Never assume another printer's offset. |
| Wipe & purge | Persistent macros in 70_wipe_purge.cfg. Adjustable coordinates, clearance, speed, pass count, extrusion and retraction. Preview without extruding and verify hardware before use. |
| Macro pack | 105 visible KMAX macros including 6 new wipe/purge macros, native definitions not renamed. Grouped in Fluidd with database backup; rollback removes only owned include. |
| Dryer | Read-only native CFS temperature and RH telemetry. DB-07 heater configuration/remote control not verified; continue using physical dryer buttons. |
| Static Wi-Fi | Opt-in local service stores profile and tests/reverts before saving; association and native client validation; no changes to ethernet. Start native DHCP until user selects and verifies a new address. |
| Update Center | On-demand local helper; Fluidd release/integration repair, compatible Moonraker checks, GitHub release discovery and verified staging. For Creality native API, no generic Moonraker replacement. Downloaded updates are not auto-executed. |
| Startup | Passive Windows SSH launcher or separately prepared persistent hook (requires known boot/recovery layout). Never write live raw flash automatically. |

## File map
- /usr/data/GuppyScreen-CFS-C-FB1-Boot: active binary, SHAs, display wrappers,
  guppyconfig.json, themes, mirror key, alignment, wifi helper/status and
  update-center-tool. Existing UI-only update backup alliance-barracuda-u17-backup.
- /usr/data/GuppyScreen-CFS-C-Calibrator: native controller backup, calibration
  and Tip Lab scripts, saved profiles and tip backups. Do not delete while
  loader is active. Fresh RC5 does not enable legacy V6 or earlier guards.
- /usr/data/K1Max-CFSC-Release: owned fresh installer metadata, owned loader,
  original native printer configs, start-passive.sh, boot hook, nginx PID
  and recovery script. Existing manually modified printers are not
  automatically migrated to this layout.
- /usr/data/printer_data/config/box.cfg, form_tip.json and printer.cfg:
  native settings, not blindly overwritten.
- /usr/data/printer_data/config/k1_macro_pack: added config and offset.vars
  (including stored wipe/purge values). Original config pack backup at
  /usr/data/.k1-macro-pack-backups. Don't restore old values from someone else's machine.
- /usr/data/fluidd: official Fluidd files plus local webcam and Guppy bridge.
  Browser mirrors printer on port 4408; protect LAN/control key.

## Daily workflows
Filament > Change Filament, Spool Setup, Colors / Cutter, Manual Extrude,
Path Calibration, Tip Forming Lab, Dryer Monitor, Wipe & Purge or Spoolman.
Tune > Z Offset, Bed Mesh, Fine Tune, Homing, Input Shaper, Belts/Shake,
Limits, TMC Autotune/Metrics. System > Wi-Fi, Printers, Touch & Mouse, System
Info, Update Center, Power Devices, service restarts. Macros and Console
remain direct buttons. Printer status has a separate paused change control.

After saving the Z offset, call KMAX_Z_OFFSET_APPLY in machine start G-code
after START_PRINT/mesh and initial tool selection, at a safe Z lift, before
the prime line. If you use the new profiles, call KMAX_START_WIPE and
KMAX_START_PURGE only after your own verified saves and safe geometry tests.
The included start code is a reference, not an assumption about your wiper.
Do not duplicate manual prime line extrusion and macro purge. Profiles
only enable motion when their persistent values and required checks are valid.
See profiles/README.md and profiles/WIPE-PURGE-START-GCODE.txt.

## Installation, upgrades and rollback
Read QUICK-START.md. Existing U14/U15/U16 upgrade only replaces approved
exact GUI and helper pairs, stages streaming copies to avoid RAM exhaustion,
checks idle, stops display, atomically moves individual verified files,
starts display, and attempts previous restore on launch failure. Native host,
guard, CFS settings, macros, Fluidd, boot and network files untouched.
If a power interruption occurs between individual renames, use upgrade-status,
retain backup and inspect; grouped multi-file activation is not atomic.
The fresh path uses a checksummed package, verifies root/geometry/sensors,
native bytecode and official Fluidd archive, stages all owned directories,
and will refuse pre-existing installation or unknown native hash.
The extras stage adds a wildcard include with exact collision checks and
backs up the prior file. The wipe/purge macro is in the same transaction.
The organizer retains unrelated Fluidd settings, stores before/after
backup, and checks for stale database writes. Macro rollback must precede
a restart and slicer calls must be removed first. Return Wi-Fi to DHCP
before disabling the fresh release manager. Stop while idle and unloaded.
If Klipper is halted, the previous manual describes owned mount recovery;
no unsafe automatic motion or force flash.

## Guard evidence and limitations
See docs/CUTTER-GUARD.md. Native driver fingerprint is not equivalent to
firmware display name, and guard V6 has not been qualified on every stock
or Creality extruder build. It remains optional and exact-baseline only.
An initial successful print confirms the normal path; paused-load recovery requires observing a natural recoverable failure and successful operator-initiated retry, without forced faults.
Never intentionally obstruct the blade. Replace damaged components and
inspect shavings with printer power disconnected.

## Source/testing
All U17 source modifications, generated art and test results are included.
Source/barracuda-u17/build-screen.sh rebuilds from the unchanged base
source/GuppyScreen-source.tar.gz with the audited MIPS cross toolchain.
No compiler required on the printer. docs/Barracuda-U7 through U16 files
are historical and provide additional implementation detail, and previous
technical manual covers original config, calibration and macro semantics.
Use the latest quick start only. TEST-RESULTS.txt separates host tests from
physical validation still required. No stable-release claim or promise of universal compatibility is made.

## RC5 integration
The header CSS and JavaScript patches are applied to both live fresh-install assets and the Update Center patch templates; the same original mirror button is moved beside the dynamic printer title. The on-demand camera implementation is included, with its validated legacy installer. CFS-C Cutter Simple V6 and the exact legacy prerequisite chain are under addons/. The separate automatic UI updater accepts an exact transition manifest, verifies GitHub asset digests and old/new file hashes, stages the three fixed GUI files and records durable rollback state. Native Klipper, control bytecode, motion settings, spool records and user calibration are deliberately outside its write scope. See wiki/Update-Center.md.

## RC5 additions
The boot-time shell watermark adjustment leaves the base reserve unchanged, disables boost and rewrites the minimum to reset transient boost. The legacy hook installer preserves existing patch.sh contents, checks syntax, backs up the file and supports marker-only removal. Fresh RC5 uses the same runtime script under both startup methods. No daemon is added. See [memory and cutter](wiki/Memory-and-Cutter.md).

The native second-cut branch is enabled in the exact reviewed unload code after rewind. The prior cutter guards remain historical optional source, not a recommended installation. The 4 mm override acts at precautionary stage 7; the native stock driver remains on disk. The power-loss V2 and print preview are separately staged optional companions.

## RC5.1 — native purge-position alignment
The saved Guppy Prime / Purge tuple uses index 0 for start X and index 2 for start Y. The operator-invoked helper patches only the reviewed native START_PRINT G1 X/Y Z30 F6000 line and [box] extrude_pos_x/y, preserves file ownership/mode and original backup files, and does not issue G-code or restart Klipper. It refuses ambiguous config layouts and does not change the GUI or CFS backend. The installer does not apply a universal location to a fresh unit. [Component guide](addons/purge-position/README.md).

## RC5.2 — owner-verified direct Guppy updates
Fresh staging reconstructs the exact tested U22 binary from the English preview
by three fixed verified strings, verifies the U22 worker, adds the reviewed
English web translation to both matching scripts, and creates the private root
store mode 0700. Historical U17 upgrade assets are retained without mutation.
U21 closes inherited file descriptors before locking and separates its log from
trial-console.log. The U22 version-only install was physically validated by the
owner. The UI action restricts writes to three specific Guppy files, uses the
existing idle check and stop/start wrappers, verifies exact hashes and stores
an atomic journal and backup. No printer config, backend, cutter, feed, boot
hook, camera or Wi-Fi changes are part of the direct updater. See
[Update Center](wiki/Update-Center.md).
