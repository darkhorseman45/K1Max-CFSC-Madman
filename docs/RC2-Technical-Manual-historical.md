# K1 Max CFS-C — Complete Technical Manual
Community RC2 · December 17, 2026

## 1. Objectives, compatibility and scope

The objective is a maintainable native CFS-C system, not replacement firmware. Preserve original controller, motion limits, thermal protection, cutter timing, native communication and adaptive mesh, while adding a usable touchscreen, CFS colors, cutter controls, remote interaction, measured filament-path calibration, tip tuning, camera and service tools. Development was on a K1 Max with a DXC extruder, CFS-C buffer/cutter and switch wired to the rear input. Stock Creality extruder is a separate selectable mode, not assumed equivalent.

Target host firmware 1.0.0.26 and 1.0.0.27, with root SSH already available. These are compatibility targets rather than separately certified builds. Both archived stock box_control.pyc copies have the same SHA-256; the individual host firmware mapping has not been established. The firmware string under box.T1.version describes the CFS box, not necessarily the host. Confirm host label in About. Installer checks the declared label plus independently validates native controller fingerprint, Python 3.8, structure, model and sensors. Unknown code or machine is refused. No root exploit, proprietary binary, raw partition image, credentials or custom printer.cfg is distributed. Firmware update must trigger fresh audit. A new unified installer is not equivalent to completed physical testing.

| Component | Status |
|---|---|
| Guppy Barracuda U6 final display | Exact compiled MIPS executable from the tested U6 update. Tony confirmed the new appearance, wake fix and paper-offset save; earlier physical cutter, manual loads and remote operation succeeded. Fresh RC2 install not tested there. |
| Path calibration | Earlier addon worked on development hardware; fresh stock wrapper integration is new. |
| Silk handoff guard | Original exact modified-driver, DXC six-mm, named silk materials only; dormant on stock. |
| Tip Lab | Original guarded implementation plus candidate allowlist for known stock hash. Native file and cache must match. |
| Fluidd/bridge | Official separate v1.38.2 archive prerequisite; local overlay, camera and nginx scripts included. Previous bridge worked; consolidated configuration awaits hardware test. |
| Macro pack | 99 genuine macro configs and organizer. Opt-in, live machine checks. Stock-hash allowance is RC candidate. |
| Passive mode | Root SSH after reboot and temporary bind mount. |
| Persistent mode | Image backup/rebuild/staging only. Fully permanent offline write and recovery validation outstanding. |

## 2. Architecture and files

Guppy LVGL uses /dev/fb1 (physical 800x480 panel) and /dev/input/event0 (Goodix touch). Native-compatible API is localhost:7125. Fluidd listens on :4408, proxies native API plus WebSocket. Its Guppy iframe accesses a loopback mirror at :7137, which captures the framebuffer and sends pointer input through a local UNIX socket to Guppy. Camera WebSocket bridge runs at :7126, forwarding other RPC to :7125; /camera/stream and /camera/snapshot forward to existing :8080. Native Klipper and Creality CFS control remain responsible for cutter, feeder, motion and thermal limits.

- /usr/data/K1Max-CFSC-Release: runtime scripts, enable flag, install.json fingerprints, original-config backups, loader, service logs.
- /usr/data/GuppyScreen-CFS-C-FB1-Boot: active Guppy, themes, config, mirror, wrapper and access code.
- /usr/data/GuppyScreen-CFS-C-Calibrator: local native controller backup, calibration source, profile.json, Tip Lab, box.cfg backups.
- /usr/data/fluidd: separate upstream UI, overlay, bridge, nginx config.
- /usr/data/printer_data/config: original box.cfg, printer.cfg and form_tip.json are not overwritten during initial installation. Only intentional calibration, Tip Lab persistence or optional macro pack alters specific data.

## 3. Installation and safe startup

Read QUICK-START.md and README.md first. New RC2 installations require a clean factory-reset baseline, backups, native setup and stock CFS-C verification. Reset does not guarantee clearing arbitrary root-level edits or firmware image changes; all independent fingerprint and conflict checks still apply. Existing working U6 installations should not reset. Verify root SSH, native CFS function, host firmware label, unloaded cutter/head/five-way, idle print state, free storage, correct model, original controller. The official Fluidd ZIP metadata must be fluidd-core/fluidd v1.38.2. Path traversal, symlinks, oversize archive and duplicate member paths are rejected. Package files are checked by SHA-256 list. RC2 uses bounded 64 KiB chunks for hashes, Guppy binary copy, archive CRC verification and Fluidd extraction, instead of retaining the whole decompressed archive or binary in memory. This reduces peak RAM on the roughly 197 MiB-class printer; real on-device fresh-install memory still needs measurement. Existing Guppy, Fluidd, patch.sh or controller modifications block fresh install. An existing customized printer is audited with sh install.sh audit; never casually replace the working configuration.

Native controller backup is created from the machine's own active original bytes and remains readable by the creality service account. Earlier installer mode 0600 caused XS2000 Permission denied when Klipper tried to read native-box_control.pyc; RC1 uses 0644, root:creality directory 0775 for profile/backup writes. The native module is wrapped via a Python 3.8-compiled loader stored in user data; original native bytes are preserved. install.json records the target and hashes. Config backup files are saved with restrictive permissions. Do not remove the original native backup while its loader is mounted.

Passive start checks idle/empty path, validates both hashes, bind-mounts our loader over the resolved native module and restarts native Klipper once when necessary. A bind mount overlays a path without writing the underlying read-only firmware. It waits for the calibration object, launches local camera bridge/Nginx, then Guppy. Native nexusp/solusp are not replaced or deliberately killed. Reboot removes temporary overlays. Windows PowerShell launcher asks for printer IP, uses built-in OpenSSH with normal host-key/credential verification and opens Fluidd. No password saved.

Persistent mode creates a new /usr/data/patch.sh only when absent. The Windows WSL Ubuntu builder automates the tested approach of reading a full original 300 MiB deplibs partition, verifying checksums and mount/boot flags, extracting SquashFS with Linux metadata, adding a synchronous startup hook to apps/etc/init.d/S51user (normal start only), rebuilding LZO/131072 and comparing complete filesystem/metadata. Hook binds loader before native Klipper starts; background helper waits for native services before screen/UI. Candidate p7/p8 mapping must agree with actual boot flag and mount. Builder only stages a normal image file in /usr/data; no automatic live partition write. A read-only mounted SquashFS can still be accessed while running, so overwriting the backing device live is not atomic. Need independently validated offline flash/recovery before completing permanent public installation. Never modify bootloader or blindly switch A/B flags. See builder README.

Earlier boot failed because 240 seconds elapsed while CFS was still preloading; 600-second waiting window added. EarlyBoot Mirror could show Guppy before CFS checks finished under an input guard, but consolidated RC1 waits for full ready/idle as a deliberate conservative default. Earlier startup code is included for reference. If waiting fails, no Guppy takeover occurs.

## 4. Guppy modifications: display, themes, touchscreen

**Framebuffer and physical owner.** First trial used /dev/fb0 (800x960) and stopped the wrong stock display; Guppy running did not mean visible. /proc/PID/fd proved actual GUI process vectorp owns /dev/fb1 (800x480, 32 bpp) and event0. Other vectorp is a supervisor. Correct detection scans proc, verifies owner, suspends only the actual owner; wrapper resumes stock on exit. Native nexusp, solusp, Klipper remain intact. Goodix event0 is physical touch; event1 is pen. Framebuffer stride 3200, 1,536,000 bytes, channels R16 G8 B0 A24; correct framebuffer direct mapping alone left stale image, so refresh/pan presentation implemented in Guppy driver. Fb1 visible mode and rotation checked.

**Dark contrast and borders.** Initial gray theme looked washed out. Sampling framebuffer proved color values e.g. #282B30 instead of black. Revised theme uses near-black #08090B, #101418, #000000 with brighter neutral borders. Restored temperature graph grid/series background so bed/nozzle colors remain visible. Added borders around all control tiles, every panel icon, e.g. spool, LED, fan, temp, main navigation; borders on settings/dialogs and print progress card for separation. Actual display and touch were confirmed between panels in development. U3 added a dedicated Z Offset panel under Printer Tuning with gauge/temp choices, live bed-up/down, saved readback, apply and abort. U4 extends the CFS-C panel theme (near-black surfaces, colored highlights, bright outlines) to all Guppy panels while retaining control callbacks and layout. U5 adds the original silver-blue manic Barracuda beside the home title and Engineering By Madman Industries credit, together with corresponding CSS-only header art for Fluidd and the mirror. CSS uses a non-interactive pseudo-element; the screen geometry, pointer event mapping and authentication are unchanged. Original driver backlight sometimes slept while the mirror remained accessible. U6 fixes the signed Never (-1 second) sentinel BEFORE conversion to milliseconds, bounds finite timer values, applies changes immediately, protects Z-offset/CFS calibration/Tip Lab panels and native running statuses, restarts inactivity timing on exit and consumes the wake gesture until release. This is an LVGL-level policy, not a forced hardware backlight register change. RC2 defaults to Never. U6 preserves the same firmware and G-code control handlers. Tony confirmed the physical paper-test display worked and saved the offset after the fix.

**Filament colors and controls.** Native box object reports connected boxes, four slot materials/colors, sensors and wheel. CFS panel decodes native color_value (often flag plus six hex digits); reads native values, not a separate invented color database. Color/material edits invoke native BOX_MODIFY_TN_DATA and refresh. Slot A–D native names T1A–T1D for first box. Cutter open/close added, invokes native cutter commands, not a custom motion axis. Cycle only with clear path and printer idle. Load/unload and manual extrude/retract controls dispatch native commands with material-appropriate heat and state preservation. Native gcode help omitted undocumented BOX_* commands; full gcode object revealed them; this is why discovery used actual registered commands rather than assumed macros.

**Acknowledgments.** Earlier Guppy declared failure after physical successful load/unload, relied on stale box.filament/last_tnn. Revised handling waits for native command completion and actual dual-sensor state. Cutter/buffer sensor and DXC/head switch are distinct; five-way indicates slot/path evidence and confirms clear return. Spool availability is not filament at the head. UI reports unknown if it cannot verify, rather than blindly confirming or automatically refeeding. User confirmed slot B physically unloaded while old UI reported uncertain, then all slots twice successfully after dual-sensor work. Native firmware remains in charge.

**Touch/mouse calibration.** Independent maps with target tests for physical Goodix and browser mouse. Test corners, center and target alignment on both separately, not by remapping hardware to browser pixels. GUI physical screen 800x480; remote pointer maps browser image into same logical coordinates. Target test is accessible in Guppy settings and works in mirror. No Linux event writes; input through local UNIX datagram socket. Pointer and mouse calibration are independent to prevent one disturbing the other.

## 5. Fluidd mirror and camera

Fluidd :4408 includes a Guppy Screen action opening iframe /guppy-screen/. Service at 127.0.0.1:7137 mirrors framebuffer BGRA to RGB PNG with bounded request threads. Mouse gestures use screen bounds, pointer capture and authenticated POST to service; socket /tmp/guppy-cfsc-remote/control.sock injects LVGL pointer. First versions crosshair disappeared and button clicks failed; final JS tracks gestures and browser localStorage remembers access key across reconnect. One key per browser origin; read key locally from remote-control.key, do not publish it. The key file is created 0600. If rotating key, stop mirror while idle, remove only key file, then restart. Remote control optional --remote. No authentication removal; Fluidd itself is a trusted-LAN app, do not expose Internet services. Remote click can move/heat hardware; supervise.

U2 keypad originally came with outer CSS changes causing bad mirror geometry. Recovery restored previous iframe/dialog HTML/JS/CSS and applied only .screen width-fit based on available viewport height preserving 5:3. No transform that distorts hit targets. Use hard browser refresh if stale. Remote service and actual physical screen remain separate.

**Camera bridge:** native NEXUSP 7125 lacks some webcam RPC compatibility. Local :7126 proxy advertises webcam support, stores webcams.json, handles webcam RPC, forwards other websocket requests upstream. Fallback direct native websocket if bridge unavailable. Relative /camera/stream and /camera/snapshot route through nginx to 8080, no hard-coded LAN IP. User confirmed previous persistent camera integration. Fresh RC1 does not automatically compete for /dev/video0: if native port 8080 isn't available, inspect native camera first and only run optional loopback camera-server-v2.py when actual device is free. Previous camera bridge start helper is reference, not blindly invoked. Fluidd static UI is official v1.38.2; old standalone updater only intended for 1.37.6 -> 1.38.2 with known archive/backup. RC1 nginx uses its own PID, /printer, /server, /access, /machine routing and SPA fallback; existing web root blocks installer. This is not a Fluidd fork. Official release https://github.com/fluidd-core/fluidd/releases/tag/v1.38.2.

## 6. Native CFS-C, DXC and stage-7 feed

Native controller already moves filament to cutter and head sensors regardless of long tube length. It handles CFS wheel, buffer, cutter, temperatures, feed, retraction and cleanup. Native slot bits are 1,2,4,8. BoxAction.extrude_process stage 7 has a one-byte payload: extra feed AFTER head switch triggers, not initial travel before detection. User added 7 mm after DXC switch; A ground, other slots worked. Reducing 7 -> 6 mm resolved load on all four slots. Tightened PTFE and stationary buffer-side lock reduced axial stretch. This is a case study, not a universal default.

Fresh installer reads exact stock fingerprint:
0fce976b60c61ae943b8bb98374c248e2c30abbe1532d884ef67664f3bfea42e
Known previously customized native fingerprint:
4ab6afde0dd18fe011080ca4cdfe7bf100e1d79ec69e891249f1bc920fcd69a5
The latter is not accepted by the fresh install, but original on-machine guard remains limited to it. Loader checks Python 3.8, exact hash, BoxAction class, extrude_process signature self/addr/num/stage, stage-7 comparison and instructions at checked offsets 34/36/42/44 plus shared slot constants, original byte 1..8 and required classes/functions. The addon clones only the native function and adds separate post-feed constant; updates one stage-7 constant operand, never changes shared slot B bit. All other native motion/cutter timing retained. Uncalibrated slots keep factory baseline. Saved per-slot profile includes native fingerprint/extruder type. Unknown state/profile is refused rather than guessing.

Earlier standalone CFS drivers, cfs_dxc.py V3/V5/V5.2/V6, sensor-swap patches, custom adopt, movement and purge macros were experiments leading to native integration. Retired from public active setup; stacking old patches would conflict. No legacy standalone rollback over new native wrapper. On development machine DXC switch wired to rear original input !PC15 under filament_switch_sensor filament_sensor. Stock Creality extruder uses actual configured switch. Do not copy this pin or change input blindly. Original IFS jam errors were diagnosed and sensor/extruder wiring replaced; some custom popup/runout handling was tried. RC1 preserves original runout and thermal protections, not silently disabling them. No universal extruder rotation distance, motor current, PID, mesh, purge coordinates or offset supplied.

## 7. Automatic filament-path calibrator

Access Guppy > Settings > CFS-C Calibration and via Fluidd mirror. Backend object cfs_calibration; commands CFS_CAL_RUN, CFS_CAL_RESET. Select DXC or CREALITY, one occupied slot or ALL, preheat suitable for selected material. Native load uses its configured material metadata; preheat selection is not a temperature override of material configuration. Start with one slot while fully idle and unloaded. Check couplings, filament grip, wheel motion, head/cutter sensor and path. Keep clear, supervise and stop if grinding or unsafe motion. No failed-test auto retry.

Measure actual wheel positions through native load/unload:
- W0 = initial wheel position; Wh = native head-switch trigger measurement.
- Effective feed path = abs(Wh - W0).
- Wc = cutter sensor edge when observable; tube estimate = abs(Wh - Wc).
- Unload path = abs(return-end wheel - return-start wheel).
These are native wheel travel estimates, not literal loose PTFE tube lengths: path includes CFS internal travel, slip and sampling uncertainty. Missing transition produces unavailable estimate. Measure both cutter and head, and verify five-way clear on unload. Reference uses two repeated complete native cycles, with observed wheel pulses, sensor-confirmed load/unload, plausibility and repeatability. Only if repeated probe shortfall and wheel tracks existing post-feed pulse, test +1 mm within DXC max 6 or stock max 4; otherwise compare -1 mm trial where appropriate (minimum optimization target stock 2 mm, overall implemented min feed 1). Candidate needs two successful complete trials. If stage 7 not observed, retain installed baseline. Never raise an already larger baseline. All selected tests must pass before any settings commit. One slot selected does not change global native probe. All connected occupied slots and repeat measurements can justify testing a one-mm reduction in extrude_material_len_for_extruder, a short post-grab native probe, not the total tube length.

On success profile.json stores per-slot feed, measured travel, extruder, fingerprint. box.cfg marked comment block documents measured load, unload, cutter-to-head estimate, per-slot feed and verified native probe increment; only supported numeric field extrude_material_len_for_extruder is adjusted when proven. No unsupported per-slot Klipper parameters. Original box.cfg dated backup; atomic writes preserve mode/owner and restore prior content if commit fails. Retain unrelated native config values. Repeated measurement is not proof of grip, motor force, absence of grinding, quality or exact tube length. No program should overwrite all local cutter/extruder/purge settings based on 1400 mm wheel travel.

Development case study, not active defaults:
| Slot | Path mm | Cutter-to-head estimate mm | Unload mm | Feed after switch |
|---|---:|---:|---:|---:|
| T1A | 1455.9 | 947.6 | 1484.6 | 6 |
| T1B | 1453.8 | 945.8 | 1478.2 | 6 |
| T1C | 1466.8 | 957.6 | 1496.8 | 6 |
| T1D | 1457.5 | 949.7 | 1488.0 | 6 |

Development parameters included extrude_material_len_for_extruder 10, first_extrude_length 25, extrude_length 20, retrude_cut_material_length 37, Tn_retrude -2, Tn_extrude 175 and buffer reserve around 30 mm. These separate physical quantities are not automatically derived from one measurement. Use Restore original settings in calibration panel while clear to restore installed baseline/probe before backend uninstall. Keep backups.

## 8. Silk handoff guard

PLA manual cycles succeeded but silk A/C tool changes produced angel hair, grinding/jam and tails because queued motion and tip sequence differ in print changes. Guard is deliberately narrow: exact customized native SHA above, DXC profile, 6 mm feed, stage 7 and material names Generic PLA-Silk or CR-Silk. Wait M400 for existing queued move, check head switch, query actual buffer (state 0 middle or 2 empty), check head again, omit redundant stage-7 feed only under those conditions. If head clears or buffer invalid, preserve native error path. No forced feed, retry, altered cutter, general PLA changes or broad silk guarantee. Dormant on stock hash. Exact original standalone guard script included for reference, not installed again over existing consolidated addon.

## 9. Tip Forming Lab and material tuning

Native config form_tip.json version 1.0.0.2; editor uses actual running form_tip_retrude_data plus disk. Backend cfs_tip_lab and CFS_TIP_APPLY/SAVE/RELOAD/UNDO/TEST. RC1 adds known stock digest as candidate, but requires compatible validated native cache and disk; otherwise editor disables itself. 51-material reference JSON provided, validated against editor schema; not automatically copied to native file. Contains PLA, silk, PETG, ABS, ASA and engineering profiles. Values are setup-specific. Each row contains four ordered entries: signed extrusion movement mm; speed mm/min; dwell seconds; temperature offset relative to native reference °C (not cumulative). Negative retracts, positive pushes. Editor bounds -20..20 mm, 60..15000 mm/min, 0..25 s, -50..0 °C; max 16 rows; summed absolute motion <=200 mm, total dwell <=60 s and net retraction. Existing empty native profiles allowed, edited profile cannot be empty. Use exact material key names and material-appropriate hotend/nozzle requirements. Do not assume all profiles safe for all hardware.

Draft edit/reorder/add/delete rows, Apply live to memory, Save backed-up JSON, Reload disk, Undo prior live value. Stale revision/external file edit blocks overwrite. Test requires idle, empty cutter/head/five-way and a connected occupied spool. Native load/unload test uses actual native profile; not equivalent to print tool change. On failure stop and cool, no automatic retry. U1 fixed unload-current behavior; U2 new full four-row keypad includes zero, decimal and negative controls; mirror recovery retained original layout and fit only. Always supervise short multicolor print with actual materials after manual test.

## 10. Native adaptive mesh, purge and historical local tuning

Development uses native Creality pressure probe prtouch_v3 and native adaptive mesh, not KAMP. Historic NATIVE_ADAPTIVE_MESH macro: BED_MESH_CLEAR then BED_MESH_CALIBRATE ADAPTIVE=1 ADAPTIVE_MARGIN=5. Start sequence cooled nozzle to 140 C for probe, then native mesh, final temperature, initial tool selection and front-edge purge line in place of native L-box drawline. Prior custom nozzle offset -0.055 and specific machine purge coordinates and buffer pump count were tested locally, not shipped as defaults. Native START_PRINT/END_PRINT, CANCEL_PRINT, geometry, mesh, heaters and slicer are not overwritten. CFS-C cuts at rear buffer, not a native purge chute. Orca prime-tower choice, flushing volumes and purge settings are separate slicer decisions. No custom OrcaSlicer build included. Paper-test macro optional workflow uses actual verified geometry. The independent AD5X and Tronxy projects are not part of this package.

## 11. 99 macros, categories, and service functions

Optional macro pack contains actual configs and standalone documentation. Run install-extras.sh --confirm-tested only after physical core tests; it invokes guarded install, idle restart, wait, status and organizer. Manual steps are in README. Adds one marked include k1_macro_pack/*.cfg and pack-local offset.vars, seven config files, 99 visible KMAX_* commands and internal helpers. Existing section collisions or pending config changes refuse install. No shell-command module or FORCE_MOVE; native operations for homes, bed moves, screws, PID, resonance, mesh, CFS state, path calibration, tip lab, fan, lights, manual heat and tuning. Geometry checks precisely X -9..306.5, Y -2..306, max Z 305, pressure probe offsets, supported bed mesh range and actual specified sensor wiring; also checks real native registered commands. Stock-hash addition in RC1 preserves those checks. Original four-screw geometry and M4 convention require physical preview. Paper Z-offset uses supervised 0.005 mm increments, explicit confirm and stored pack-local value; does not inherently replace pressure probe. Do not run all calibration macros as a batch. Follow exact instructions in optional/K1Max-Macro-Pack-v1/README.txt.

Organizer only writes server.database.item namespace fluidd key macros with exact previous backup, preserves unrelated settings, stale-write detection/idempotence and rollback. Development user confirmed categorization. Groups: Motion/Parking 10, Calibration 18, Z-Offset/Paper 14, CFS-C/DXC/Tip Lab 28, Heat/Filament 9, Fans/Lighting 5, Live Tuning 5, Diagnostics/Service 10. No movement from database operation. Full individual macro descriptions in appendix.

## 12. Diagnostics and restoration

Read-only SSH:
    ps | grep -E 'guppyscreen|vectorp|nginx'
    tail -n 50 /usr/data/GuppyScreen-CFS-C-FB1-Boot/trial-console.log
    tail -n 40 /usr/data/GuppyScreen-CFS-C-FB1-Boot/mirror-console.log
    tail -n 40 /usr/data/K1Max-CFSC-Release/boot.log
    tail -n 50 /usr/data/printer_data/logs/klippy.log
    curl 'http://127.0.0.1:7125/printer/objects/query?box&idle_timeout'
    curl 'http://127.0.0.1:7125/printer/objects/query?cfs_calibration'
    curl 'http://127.0.0.1:7125/printer/objects/query?cfs_tip_lab'

BusyBox curl may not support -s. Native box state, wheel, material bitmap and five-way occupancy are not identical to head detection. If mirror works but physical screen black, check physical panel sleep and frame presentation. Do not randomly write to framebuffer driver registers or run multiple GUIs. Wrapper normally resumes stock on exit; safely reboot while idle if stale. If missing camera, check native snapshot and :8080, bridge :7126; if missing mirror, Guppy process and :7137. If Klipper startup XS2000 permission error, verify native backup ownership, mode and path, never delete it. CAN Flight Recorder optional script can collect bounded native diagnostics; not a controller replacement, not auto-started; review free disk and privacy before collecting/log sharing. Usage start/status/stop/pack/self-test; review script before use.

Rollback order while idle and unloaded:
1. If macros installed, use standalone guarded install.py rollback as documented, restart while idle and organizer rollback independently. Preserve unrelated changes; don't overwrite entire printer.cfg with earlier backup.
2. Tip Lab Undo/Reload or choose verified backup form_tip.json after diff, restart if disk changed externally. Calibration Restore original settings removes profile and reverts tested native probe. Retain original backup copies.
3. Run sh /usr/data/K1Max-CFSC-Release/disable-and-restore.sh. Stops Guppy and resumes vectorp, removes release's own exact bind mount (verifies native digest), restarts Klipper, stops own web processes. Keeps backups/config/results. If API halted and check refuses, disable /usr/data/K1Max-CFSC-Release/enabled and /usr/data/GuppyScreen-CFS-C-FB1-Boot/autostart.enabled markers only, safely reboot. Do not delete original native backup while loaded or overwrite unknown mounts. Passive reboot clears mount; permanent hook becomes no-op when disabled.
4. To remove actual persistent SquashFS hook requires separately validated offline restoration of matching original image. Don't live-flash or modify A/B flag. RC1 contains no raw writer.
5. Firmware updates: disable customization, retain backups, re-audit new native code; never bind previous loader to different firmware.

## 13. Release validation plan

Separate test matrix for .26/.27 host and DXC/stock extruder. Record host label, stock SHA, CFS firmware, hardware/sensor wiring, tube routing, baseline feed and config without passwords/serial. Test passive fresh install, restart/reboot/fallback; physical and remote touch targets; sleep/wake and long idle; saved mouse key; native camera snapshot/stream; all colors/edit metadata; cutter open/close empty; each slot load/unload twice; one-slot calibration then ALL; sensor/failure rejection; profile/config restore; Tip Lab draft/save/reload; PLA/silk and repeated actual print color changes; end unload; macro preview and motion/tuning; clean rollback. Test permanent boot only after separate recovery/write validation. Each matrix combination must pass before declaring production compatibility. A failed check blocks that version/setup; do not force it. Offline tests simulate only and do not establish real motor, temperature, cutter or print performance.

## 14. Source and forensic provenance

Actual Guppy U6 binary 0.0.21-CFSC-MADMAN-BARRACUDA-U6, ELF32 static little-endian MIPS32r2, SHA-256 2287c2cb5e30da3d2b1c018f7c183c1f3cc477da776d0bf2514ade9ef2575779. Full base archive SHA-256 0b6a8b42034d94e2a2a4cde813b5d84b9cd2e3de6f812f5543de5028444476af. The historic V1/U1/U2 sources are retained; the complete final U6 overlay includes the later panel and compiled mascot asset. Build on a Linux PC using source/barracuda-u6/build-screen.sh /path/GuppyScreen-source.tar.gz /path/toolchain/bin with the original Ingenic GCC 7.2 MIPS toolchain (not bundled). The Core ZIP omits only the large base source archive; the full release includes it. Do not attempt a build on the printer. The compiled U6 binary is preserved byte-for-byte, not rebuilt for RC2. GPL license retained; upstream third-party licenses in base archive. Original stage-specific documentation and older recovery scripts are archival references, not RC2 instructions. No Creality proprietary modules, credentials for individual printers or filesystem images distributed.

## 15. Saved Z-offset in everyday printing

Requires the active 99-macro pack (install-extras.sh after initial hardware verification). Home > Printer Tuning > Z Offset. Unload and cool to clean the nozzle and plate; remove gauge during homing/mesh. Select measured paper/gauge thickness, appropriate calibration temperatures and native mesh or home-only. Wait for bed-center placement. Bed UP brings bed closer to nozzle (negative Z); Bed DOWN moves away (positive Z). Adjust in small steps, stop when slight drag is reached, Save paper offset and confirm. The macro retreats, saves the candidate, restores the previous live offset and cools heaters. Abort cancels without saving. Fine Tune remains separate for live first-layer adjustments. Save live offset only after a verified adjustment and while idle. Apply saved now is only allowed when homed, idle and at safe Z.

Persistence uses SAVE_VARIABLE for k1_paper_offset in /usr/data/printer_data/config/k1_macro_pack/offset.vars. This is a pack-local stored G-code offset, not a changed native probe calibration. Native START_PRINT/mesh can reset live offset, so the saved value must be applied AFTER those actions and initial tool selection. Apply macro is absolute, not additive, avoiding accumulation. In the supplied profiles/Orca-K1Max-CFSC-Start-Saved-Z.gcode the call appears just after G1 Z3.00 F3000 and before the prime-line descent. Safe Z range is 2..279 mm. Remove any old hard-coded offset; do not double apply. Use the provided four-pass prime sequence only with the matching native START_PRINT and absolute extrusion settings. Otherwise just insert the saved-offset macro in your own verified start G-code. No slicer or native start macro is automatically replaced; first-layer validation still required.

## 16. RC2 change history and prior update lineage

- U3: paper test, Z offset saved/readback, tuning navigation. Macro pack stores offset; no firmware edit.
- U4: complete visual redesign retaining existing printer actions. Full Python update installer hit OOM on development printer; shell streaming replacement succeeded. RC2 stages by streaming rather than installing U3/U4 separately.
- U5: original Barracuda artwork on physical Guppy and Fluidd headers, branding. UI callbacks unchanged.
- U6: sleep and calibration wake guard. Latest confirmed physical paper-test save and screen operation. Fresh RC2 incorporates U6 directly.
- RC2: new quick start/clean factory reset guidance, common SSH default (reported, not guaranteed), optional Orca profile, current documentation, memory-bounded installer, package hashes and updated checks. RC1 and historical artifacts preserved for provenance. Do not stage RC2 over an existing customized installation.


## Appendix A. Every macro command and its role
K1 MAX MACRO PACK V1 - FLUIDD CATEGORY GUIDE
Create these categories in Fluidd Settings > Macros and assign each item.
The installer does not change Fluidd UI files or its database.

MOTION / PARKING (10)
------------------------------------------------------------
KMAX_MOVE_HOME_ALL - Home XYZ using native Creality homing
KMAX_MOVE_HOME_X - Native home X
KMAX_MOVE_HOME_Y - Native home Y
KMAX_MOVE_HOME_Z - Native home Z
KMAX_MOVE_CENTER - Move to bed center with clearance
KMAX_MOVE_PARK - Park toward front left, inside safe area
KMAX_MOVE_BED_UP - Raise bed toward nozzle by DISTANCE mm
KMAX_MOVE_BED_DOWN - Lower bed away from nozzle by DISTANCE mm
KMAX_MOVE_MAINTENANCE - Lower bed to a safe 280 mm machine position
KMAX_MOVE_MOTORS_OFF - Disable steppers only after confirming

CALIBRATION / BED SCREWS / PID / SHAPER (18)
------------------------------------------------------------
KMAX_CAL_FULL_MESH - Native full-bed mesh; confirm unloaded and clean nozzle
KMAX_CAL_MESH_REPORT - Display currently loaded mesh
KMAX_CAL_MESH_CLEAR - Clear current live mesh (no config save)
KMAX_CAL_MESH_LOAD_DEFAULT - Load stored default mesh (no config save)
KMAX_CAL_PROBE_ACCURACY - Native probe repeatability test at center
KMAX_CAL_SCREW_PREVIEW - Move above four screw positions at a safe height
KMAX_CAL_SCREW_TEST - Native four-screw tilt test (M4, verified locations)
KMAX_CAL_SCREW_MANUAL_INFO - Show screw coordinates and directions guidance
KMAX_CAL_RESONANCE_X - Native resonance sweep for X; no config save
KMAX_CAL_RESONANCE_Y - Native resonance sweep for Y; no config save
KMAX_CAL_BELT_A - CoreXY diagonal belt resonance measurement; raw data
KMAX_CAL_BELT_B - CoreXY diagonal belt resonance measurement; raw data
KMAX_CAL_INPUT_SHAPER - Calibrate native input shaper; review result before saving
KMAX_CAL_ACCEL_NOISE - Measure accelerometer noise without movement
KMAX_CAL_ACCEL_QUERY - Read native accelerometer
KMAX_CAL_PID_HOTEND - PID tune hotend; no automatic SAVE_CONFIG
KMAX_CAL_PID_BED - PID tune bed; no automatic SAVE_CONFIG
KMAX_CAL_CONFIG_SAVE - Save pending Klipper tuning changes; native restart

PAPER Z-OFFSET / SAVED OFFSET (14)
------------------------------------------------------------
KMAX_Z_PAPER_START - Paper test at bed center; confirm clear bed, unloaded clean nozzle
KMAX_Z_BED_UP_005 - Raise bed 0.005 mm during paper test
KMAX_Z_BED_UP_010 - Raise bed 0.010 mm during paper test
KMAX_Z_BED_UP_025 - Raise bed 0.025 mm during paper test
KMAX_Z_BED_UP_050 - Raise bed 0.050 mm during paper test
KMAX_Z_BED_DOWN_005 - Lower bed 0.005 mm during paper test
KMAX_Z_BED_DOWN_010 - Lower bed 0.010 mm during paper test
KMAX_Z_BED_DOWN_025 - Lower bed 0.025 mm during paper test
KMAX_Z_BED_DOWN_050 - Lower bed 0.050 mm during paper test
KMAX_Z_PAPER_ACCEPT - Accept and persist candidate; retreat and cool down
KMAX_Z_PAPER_ABORT - Cancel paper test without saving offset
KMAX_Z_OFFSET_SHOW - Show saved paper offset and current active G-code offset
KMAX_Z_OFFSET_SET - Save a previously verified offset without movement
KMAX_Z_OFFSET_APPLY - Apply saved absolute offset AFTER native start/mesh at safe Z

CFS-C / DXC / TIP LAB (28)
------------------------------------------------------------
KMAX_CFS_LOAD_A - Load CFS-C slot A using native DXC handoff
KMAX_CFS_LOAD_B - Load CFS-C slot B using native DXC handoff
KMAX_CFS_LOAD_C - Load CFS-C slot C using native DXC handoff
KMAX_CFS_LOAD_D - Load CFS-C slot D using native DXC handoff
KMAX_CFS_UNLOAD - Native CFS pullback with existing tip forming routine
KMAX_CFS_STATUS - Native CFS buffer, five-way, material, cutter and DXC sensors
KMAX_CFS_BUFFER - Query native buffer state box 1
KMAX_CFS_DXC_SENSOR - Read rear DXC head sensor
KMAX_CFS_CUTTER_SENSOR - Read cutter sensor and motor position
KMAX_CFS_HARDWARE - Native CFS box state and hardware status
KMAX_CFS_FIRMWARE - Native CFS firmware version and serial number
KMAX_CFS_WHEEL - Read measuring wheel without resetting it
KMAX_CFS_REMAINING - Query native remaining filament for all slots
KMAX_CFS_RFID - Refresh native RFID material information with path unloaded
KMAX_CFS_AUTO_REFILL - Enable or disable native same-material auto refill explicitly
KMAX_CFS_REFILL_IGNORE_COLOR - Allow native refill to ignore color; explicit enable or disable
KMAX_CFS_SLOT_STATUS - Show material occupancy and slot information
KMAX_CFS_CUTTER_OPEN - Move cutter with unloaded clear path only
KMAX_CFS_CUTTER_CLOSE - Move cutter with unloaded clear path only
KMAX_CFS_COLOR - Set slot color with six-digit RGB hex
KMAX_CFS_PATH_CALIBRATE - Run existing DXC path calibrator, not a new driver
KMAX_CFS_CAL_STATUS - Read existing calibration profile
KMAX_CFS_TIP_SAVE - Existing Tip Lab save action, no restart
KMAX_CFS_TIP_UNDO - Existing Tip Lab undo action, no restart
KMAX_CFS_TIP_RELOAD - Existing Tip Lab reload action, no restart
KMAX_CFS_TIP_TEST_SILK - Existing Tip Lab native load/unload test; match slot material
KMAX_CFS_TIP_TEST_PLA - Existing Tip Lab native load/unload test; match slot material
KMAX_CFS_TIP_STATUS - Report live Tip Lab status

PREHEAT AND COOLDOWN (6)
------------------------------------------------------------
KMAX_HEAT_PLA - Preheat PLA (adjust temperatures for material)
KMAX_HEAT_SILK - Preheat SILK (adjust temperatures for material)
KMAX_HEAT_PETG - Preheat PETG (adjust temperatures for material)
KMAX_HEAT_ABS - Preheat ABS (adjust temperatures for material)
KMAX_HEAT_ASA - Preheat ASA (adjust temperatures for material)
KMAX_HEAT_COOLDOWN - Turn off nozzle and bed heaters while idle

MANUAL FILAMENT (3)
------------------------------------------------------------
KMAX_FILAMENT_EXTRUDE - Manual extrude; CFS retract interlocked
KMAX_FILAMENT_RETRACT - Manual retract; CFS retract interlocked
KMAX_FILAMENT_NOZZLE_CLEAN - Run native nozzle cleaning routine (unloaded)

FANS AND LED (5)
------------------------------------------------------------
KMAX_FAN_MODEL - Set model fan, 0..100 percent
KMAX_FAN_SIDE - Set side fan, 0..100 percent
KMAX_FAN_CHASSIS - Set chassis fan, 0..100 percent
KMAX_FAN_ALL_OFF - Stop all controllable fans when idle; hotend fan stays automatic
KMAX_LED - Set LED brightness, 0..100 percent

LIVE TUNING (5)
------------------------------------------------------------
KMAX_TUNE_FLOW - Change live extrusion multiplier percentage
KMAX_TUNE_SPEED - Change live speed multiplier percentage
KMAX_TUNE_PRESSURE_ADVANCE - Set live pressure advance, no automatic config save
KMAX_TUNE_ACCELERATION - Set live acceleration limit; no config save
KMAX_TUNE_RESET_SPEED_FLOW - Return speed and flow to 100 percent

DIAGNOSTICS AND SERVICE (10)
------------------------------------------------------------
KMAX_DIAG_POSITION - Report native machine and G-code positions
KMAX_DIAG_ENDSTOPS - Query native endstops
KMAX_DIAG_PROBE - Read native pressure probe status
KMAX_DIAG_TMC_X - Read X motor driver registers
KMAX_DIAG_TMC_Y - Read Y motor driver registers
KMAX_DIAG_TMC_Z - Read Z motor driver registers
KMAX_DIAG_TMC_E - Read extruder driver registers
KMAX_DIAG_PRINTER - Report machine status and motion limits
KMAX_DIAG_RESTART - Restart Klipper while idle, confirm first
KMAX_DIAG_FIRMWARE_RESTART - Firmware restart while idle, confirm first

