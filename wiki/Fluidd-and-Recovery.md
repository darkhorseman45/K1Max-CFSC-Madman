# Fluidd, Orca, camera and print recovery

[Wiki Home](Home.md)

## Fluidd / Guppy mirror
Open http://PRINTER-IP:4408/ on a trusted LAN; the barracuda Guppy Screen button is beside the current Fluidd printer name in the header. It opens the 800×480 mirror. The local access code is retrieved over trusted SSH:

```sh
cat /usr/data/GuppyScreen-CFS-C-FB1-Boot/remote-control.key
```

Enter once; the browser remembers authorized control. Do not share the code. Physical touch and browser pointer operate the same Guppy screen. Use Touch & Mouse to calibrate them independently. If OrcaSlicer Device tab shows the old bottom-right button while ordinary Fluidd shows the header, reload/clear the embedded WebView cache only, not slicer profiles or G-code. Orca and standalone browser may cache different asset versions.

## On-demand camera
The reviewed legacy camera patch starts FFmpeg when a stream/snapshot client asks for frames and stops five seconds after the last client leaves. The small HTTP service remains available. Verify in SSH:

```sh
curl 'http://127.0.0.1:8080/status'
```

Expected idle clients=0, capture_running=false, ffmpeg_pid=null on upgraded on-demand service. When viewing, clients and a PID appear. Background clients can keep capture active; close all viewers to test. Native camera ownership is preserved in fresh installations; do not replace unknown camera service code.

## Pause recovery
Use the native pause controls and verify the filament path. V6 supports operator-triggered retry of the actual failed target after a verified prior unload, with clear cutter/head path and safe parked position:
```gcode
CFSC_CUTTER_STATUS
CFSC_RECOVER_LOAD CONFIRM=1
```
The print remains paused; check both sensors and actual loaded slot before Resume. Do not bypass rejected recovery state. This does not recover lost Z coordinates.

## Power-loss recovery limitation
Creality's native saved power-loss record is not a reliable substitute for a confirmed physical Z position. Tony's recovered file resumed above the part. RC4 does not claim reliable automatic height recovery; it does not rewrite the power-loss record or blindly restart a mid-file print. Back up the original record for diagnosis; use a separately verified recovery process or restart the job if position cannot be established. 
