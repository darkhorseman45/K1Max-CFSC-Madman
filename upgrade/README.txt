ALLIANCE ELECTRONICS — BARRACUDA U17: MANIAC SIDEBAR
Rooted K1 Max CFS-C | 800 x 480 physical touchscreen and Fluidd mirror

U17 includes U16's entire reorganized interface, Alliance Electronics credit,
barracuda, and "Serious Engineering. Questionable Mascots." slogan.
Each sidebar tab has a unique original mascot (Home house, Filament spool,
Tune dial, Macros scrolls, Console terminal and System gear). All six labels
and highlighted borders remain. Artwork is rendered inside the existing
LVGL button matrix; no input overlay, extra navigation event, motion command
or function change. Artwork and captions both retain the complete tap target.

EXISTING U14 / U15 / U16 INSTALLATIONS
Do not install during a print, paused print, preload, calibration, or an
unsaved Tip Lab / Z paper test. Extract this folder, then while idle:
    sh install-alliance-u17.sh check
    sh install-alliance-u17.sh install
    sh install-alliance-u17.sh status
The installer verifies exact display and update worker hashes, idle state,
and the Tip Lab v3 backend. It stages the replacement and saves the prior
binary, SHA-256 file and helper in alliance-barracuda-u17-backup. It stops
and restarts only the display and mirror. It does not change Klipper, CFS-C,
cutter guard, calibration, box.cfg, saved offsets, Wi-Fi, macros, startup,
spool values, mirror credentials or Fluidd files. Restore the exact prior
display while idle with 'sh install-alliance-u17.sh restore'. If a successful
install was interrupted before screen start, 'finish' starts it when idle.
Do not retry blindly if status reports a mixed state.

NAVIGATION
Home: temperatures, graph, print status, Homing, Filament, Fans, LED, Print.
Filament: Change Filament, Manual Extrude, Colors / Cutter, Spool Setup,
Dryer Monitor, Spoolman, Path Calibration, Tip Forming Lab, Wipe & Purge.
Tune: Bed Mesh, Z Offset, Fine Tune, Homing, Input Shaper, Belts/Shake,
Limits, TMC Autotune, TMC Metrics.
Macros: existing macro list. Console: existing G-code console.
System: Wi-Fi, Printers, Touch & Mouse, System Info, Update Center,
Power Devices, Restart Klipper, Restart Firmware, Restart Guppy.

TECHNICAL
MainPanel uses the existing six native LVGL btnmatrix buttons with scoped
DRAW_PART_BEGIN/END callbacks. The original label opacity and state are
preserved; the normal label is redrawn centered below 46x46 transparent art.
If dimensions are insufficient, native text-only rendering remains.
New images are compiled as BGRA LVGL TRUE_COLOR_ALPHA static resources
(50,784 bytes total). No new per-frame allocations or network traffic.
Only source main_panel.cpp, the asset file, the version banner and updater
version differ from U16. No guard or sensor code changed. Both mirror and
physical display render the same framebuffer, so the artwork is identical.
The included previews are actual mocked LVGL renders (not a design mockup).
See tests/renderer-results.txt and installer-results.txt. Physical U17 and
long-run cutter recovery are pending. No publication to GitHub performed.

Build from the original Guppy archive and cross-compiler using
build-screen.sh on a Linux PC. Source overlay and original new art included.
The original legacy repository / manifest product identifiers remain to
preserve Update Center compatibility.
