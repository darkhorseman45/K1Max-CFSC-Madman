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
Use native pause/resume controls and verify the actual filament path and slot before resuming. The old V6 cutter latch and recovery commands are historical and not required by RC5.

## Automatic power-loss recovery V2
On the exact reviewed firmware and permanent-root installation, install while idle:
```sh
python3 addons/power-loss/Alliance-PLR-Automatic-V2.py install
/etc/appetc/init.d/CS55klipper_service restart
```
Start a new print to create matching checkpoints. After a power loss, select the normal Recover Print option. V2 restores the matching recorded commanded machine Z using native recovery. No Fluidd commands required. It assumes the bed has retained its physical height without power; this is not an absolute height sensor and the last checkpoint can predate the outage. If the bed moved or the checkpoint is invalid, do not select recovery. Optional diagnostic: `ALLIANCE_PLR_STATUS`. The recovery-specific field test is not established by successful normal prints. Rollback: replace install with restore and restart while idle.
