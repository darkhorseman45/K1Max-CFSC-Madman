# Filament hub

[Wiki Home](Home.md)

![Filament hub](../source/barracuda-u17/previews/03-filament-hub.png)

## Change Filament
Select the occupied native CFS-C slot. Set appropriate idle nozzle temperature if required. Unload Current unloads the previously loaded slot, not the future selection. Confirm both cutter and head sensors clear; replace the spool and Load Selected. Wait for confirmation instead of clicking again. Use Cool Nozzle when done. 

During a verified pause, this panel supports replacement of the **currently mapped native slot only**, with compatible material. It does not remap the slicer tool or automatically resume. Keep the nozzle parked and discharge clear. Unload, replace, load and confirm before choosing Resume in Print Status. Native state, job identity, slot and sensors must agree. If state is unavailable the job remains paused.

![Change Filament](../source/barracuda-u17/previews/31-change-filament.png)

## Spool Setup
Select a mascot spool card, then choose the native material type and Save Spool Type. Change metadata only when idle, occupied and path clear. RFID-protected records are read-only; inactive boxes cannot be selected. Native type changes reset the remaining-length estimate to 100%; this is not a measurement. Confirm the displayed color chip and material. Open Colors / Cutter for color metadata and cutter actions.

![Spools](../source/barracuda-u17/previews/33-spool-setup.png)

## Colors / Cutter and Manual Extrude
Select an occupied slot, set its native color and confirm readback. Cutter controls actuate real hardware; verify the exact position and a clear path before manual actuation. On the reviewed native controller, RIGHT=1 is the normal feed endpoint, LEFT=2 the cutting-sequence endpoint. See [Native double cut](Memory-and-Cutter.md). Manual Extrude controls nozzle heating, native load/unload, extrusion distance and retract; extrusion requires the correct material temperature. Both sensor states inform native load/unload confirmation.

## Spoolman
If the separate Spoolman service is configured and supported, select a spool and assign it using the displayed service records. This is independent of native CFS-C material metadata. Missing service is not a CFS-C error.

## Related panels
[Calibration and Tip Lab](Calibration-and-Tip-Lab.md) · [Wipe & Purge](Wipe-Purge.md) · [Dryer Monitor](System.md#dryer-monitor)
