# Troubleshooting

[Wiki Home](Home.md)

| Symptom | First check |
|---|---|
| HTTP 503 / Klipper not ready | Wait for native startup and CFS preloading; do not repeatedly restart. Check Klipper process/log and `preflight.py`. |
| Expected one WLAN DHCP process | Inspect native WLAN clients; do not indiscriminately kill them. Recheck after native boot settles. |
| Mirror frozen or black | Check Guppy process, actual stock display and trial log; test wake and independent touch calibration. |
| Fluidd header stale in Orca | Refresh the embedded browser cache. Verify the header in ordinary browser first. |
| Klipper disappears during print | Inspect `dmesg` for OOM; inspect memory and camera clients. The observed kernel killed Klipper; camera-on-demand reduces continuous resource use, not a guarantee against OOM. |
| CFS load fails near buffer, scraping or shavings | Distinguish native feed status from cutter endpoint. Tony observed inadequate blade pass-through clearance on two blades. Sensor endpoint alone cannot establish smooth passage. Escalate defective parts to supplier; avoid increasing feed force or distance to overcome a restriction. |
| Tip Lab heater remains on | Confirm the target in Fluidd, use Cool Nozzle, and investigate if zero target is not confirmed. |
| Filament unload confirmation missing | Query both the cutter and toolhead sensors; a command acknowledgement alone is not proof that the filament moved. |
| Native feed fails | Inspect path and actual loaded/target slot. Do not resume until native feed succeeds. |
| Post-restart recovery prints above part | Use the reviewed automatic V2 recovery add-on and verify the saved position assumptions. See the recovery guide. |

## Read-only diagnostics
```sh
curl 'http://127.0.0.1:7125/printer/objects/query?box&webhooks&print_stats&idle_timeout&virtual_sdcard&pause_resume'
curl 'http://127.0.0.1:7125/printer/objects/query?cfs_calibration'
cat /proc/sys/vm/watermark_boost_factor
tail -n 40 /usr/data/GuppyScreen-CFS-C-FB1-Boot/trial-console.log
tail -n 40 /usr/data/printer_data/logs/klippy.log
free -m
```

On firmware that exposes the object name differently, unavailable data is not a confirmed clear state. Check G-code cutter endpoint and head sensor:
```gcode
CUT_GET_MOTOR_POS_STATE
CUT_GET_FILAMENT_SENSOR_STATE
QUERY_FILAMENT_SENSOR SENSOR=filament_sensor
BOX_GET_BUFFER_STATE ADDR=1
```

Report the exact version, extruder, firmware, material, slot, last successful operation, guard state and a sanitized excerpt. Remove passwords, keys, serials, SSIDs, IPs and user names before posting. Include the relevant [validation](../VALIDATION.md) and [cutter field finding](../docs/CUTTER-BLADE-FINDING.md).

## Startup or filament-load carriage parks against the left frame
Inspect the native START_PRINT parking move and box.cfg extrude_pos_x/y. If both still use X0 Y50, verify a clear saved prime-line start and follow [RC5.1 purge-position alignment](../addons/purge-position/README.md). This addresses the two identified coordinates, not every possible pause/parking motion or filament failure. Do not alter axis limits or cutter/feed distances to fix a parking position.
