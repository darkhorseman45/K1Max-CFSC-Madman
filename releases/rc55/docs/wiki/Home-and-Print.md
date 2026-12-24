# Home, print files and print status

## RC5.5 Live Preview R1

Completed layers brighten from the bottom upward; remaining layers stay shaded. The separate print progress bar is unchanged. Layer markers and file position drive the image when available; native layer/Z fallback is used otherwise. This is a static thumbnail shading approximation, not a new 3D viewer. See [RC5.5](RC5.5.md).


[Wiki Home](Home.md)

The left sidebar is always categorized: Home, Filament, Tune, Macros, Console, System. The same UI runs on the printer and in the Fluidd Guppy mirror.

![Home](../source/barracuda-u17/previews/01-home.png)

- **Temperature tiles / graph:** actual and target temperatures are color-coded. Tap the relevant heater to set its target; observe actual temperature. Zero target commands heat off, not instantaneous cooling. Graph traces track readings and grid lines aid comparison.
- **Homing / Move:** home required axes first, select step size and move relative to current position. Confirm clear travel. A displayed position is not proof of physical clearance.
- **Filament:** opens the categorized Filament page. Use the matching native slot and material (see [Filament](Filament.md)).
- **Fans:** use each named fan slider/control; check actual fans. Native firmware may own some automatic fans.
- **LED:** adjust the printer light where supported.
- **Print:** browse G-code files, select the intended filename and review preview/confirmation before starting. Use a file sliced for this model and correct tool mapping.
- **Print status:** active filename, progress, time estimates and controls appear in a separated bordered card. Pause waits until firmware reports pause; Resume continues native print only after fault resolution; Cancel abandons the job. Print percent is SD-file progress, not necessarily elapsed time or completed layers.
- **Paused print:** Filament opens coordinated same-slot replacement. See [Filament](Filament.md) for restrictions. Continue only after verifying actual slot and sensors. Do not restart Klipper for a normal paused replacement.

![Print status](../source/barracuda-u17/previews/26-print-status.png)

Emergency stop is the native stop command; expect print interruption. Do not use it as routine pause.
