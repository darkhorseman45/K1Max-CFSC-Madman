# RC5.1 — align native purge parking

The owner reported successful DXC filament loading and normal color changes on
his 2023 K1 Max S11 with CFS-C after changing two native parking locations.
The previous park at X0 Y50 was near the left frame. His saved prime-line
start was X15 Y5.

## Existing RC5 / U17 and first-time setup

1. Finish the print. In Filament > Wipe & Purge > Prime / Purge, save the
   verified profile for your machine. Preview the physical route first.
   The native CFS park is used for both initial loading and subsequent
   material changes: check that this location is appropriate throughout
   a print and that hardware, model, prime tower and fixtures clear it.
2. Extract the RC5.1 archive and transfer its RC5-named folder to /usr/data.
   Existing owners do **not** factory reset or run the full installer.

       cd /usr/data/Alliance-K1Max-CFSC-Release-RC5
       sh install.sh purge-position-check
       sh install.sh purge-position

   The check is read-only. The install requires an idle connected printer
   and reads the start X/Y from the saved Guppy purge profile (indices 0 and 2).
   It reports the two files, backs up both configs under
   /usr/data/printer_data/alliance-purge-position-*, and changes just the
   coordinates. An already aligned setup is a no-op. It refuses nonmatching
   macro layouts rather than guessing a custom motion.
3. If changed, run `RESTART` in Fluidd once while idle. Supervise initial
   loading and a short multicolor print. If the profile location changes in
   future, explicitly rerun the alignment once after verifying the new
   location. Nothing runs on profile save, boot or during a print.

For the owner's profile, the exact coordinate-only edit was:

    # printer.cfg, [gcode_macro START_PRINT]
    G1 X15 Y5 Z30 F6000
    # box.cfg, [box]
    extrude_pos_x: 15
    extrude_pos_y: 5

The prior Z30 clearance and F6000 travel, and all other settings, are retained.
No cutter guard, feed distance, retraction, extrusion volume, homing, Z offset,
or screen change is included. This does not claim to fix every source of an
X-8 pause or other parking motion.

## Rollback

The installer prints the exact backup directory. While idle, compare the
backups with current files; if there were no later unrelated edits, restore
the two original files using `cp -p` from the printed backup directory to
/usr/data/printer_data/config, then run RESTART once while idle. If there have
been other edits, restore only the prior three edited lines. Do not replace
a later calibration or unrelated settings.

## Validation

The manual X15/Y5 correction was field-tested by the owner on December 22,
2026, including successful startup, filament loading and color changes.
The packaged helper is offline-tested; it has not separately been run on
a physical printer. Different setups require their own verified coordinates.
