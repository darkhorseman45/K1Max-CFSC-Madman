# Wipe & Purge (Manic Poop)

[Wiki Home](Home.md)

![Wipe and purge](../source/barracuda-u17/previews/36-wipe-purge.png)

## Configure your physical wiper
Filament > Wipe & Purge > Nozzle Wipe. Set Left X, Right X, fixed Wipe Y, Contact Z, right-to-left pass count, speed in mm/s and Clearance Z. X left must be smaller than X right. Contact Z is the actual installed rubber height and clearance must exceed contact by at least 2 mm. Confirm all fixture and axis clearances for *your* printer. Save profile writes the active tab only, with no motion.

## Configure prime/purge line
Prime / Purge tab: Start X, End X, Start Y, Line Z, alternating Passes, signed Y step, Total E (mm of filament), speed (mm/s), Retract E and Exit Z. Total E is split across passes. It is distinct from the CFS color-change purge volume. No universal location is installed. 

For illustration only, the original front-left 85 mm line had X15–X100, Y5, Z0.28, 4 passes, Y step 0.40, total E60, 10 mm/s, retract 0.60, exit Z2. Your build plate/fixture and material may require different settings.

## Test and use
Home, establish the verified saved Z offset and check a clear bed. Preview Path travels at clearance with no extrusion; visually verify it. Run Test executes the active draft without saving it. Start with one slow wipe; when purging, use a suitable already-heated nozzle with filament loaded. The panel does not turn on heaters automatically. Inspect and save once satisfied; Reload discards unsaved edits.

After your existing native START_PRINT, initial tool selection, final nozzle temperature and safe Z lift, use the verified saved profile:

```gcode
KMAX_Z_OFFSET_APPLY
KMAX_START_WIPE
KMAX_START_PURGE
G92 E0
```

Choose wipe/purge order appropriate to your verified installation. Remove the old hard-coded custom wipe and prime lines so they don't run twice. Preserve native CFS logic and mesh. See [U8 technical notes](../docs/Barracuda-U8-historical.txt).

## RC5.1: align the native startup and CFS purge parking
The owner found that native startup/filament loading parked at X0 Y50, near the left frame. Moving both native X/Y settings to his saved prime-line start X15 Y5 corrected startup and color changes on his K1 Max S11/DXC. For your own verified saved coordinates use [the purge-position helper](../addons/purge-position/README.md) once while idle. It changes only START_PRINT X/Y and box.cfg extrude_pos_x/y, retaining Z30/F6000. No automatic profile-edit or boot-time changes. Native CFS uses the same park during material changes, so confirm it is clear throughout your print.
