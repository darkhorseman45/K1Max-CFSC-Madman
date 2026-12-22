# System, macros and monitoring

[Wiki Home](Home.md)

![System hub](../source/barracuda-u17/previews/17-system-hub.png)

## Wi-Fi / IP configuration
Enable the optional manager from the installer after native Wi-Fi and idle checks. Read current SSID, IPv4 address, gateway and netmask. Use DHCP by default; choose a static address only approved or reserved by your router, enter the actual subnet/gateway/DNS and Test/Apply. Confirm reconnection and Save. A changed IP can drop your SSH and Fluidd; keep local touch available. Return to DHCP if needed. This does not configure Ethernet or guess a new address. Multiple native WLAN DHCP processes require diagnostics first, not forced termination.

## Printers
Select an existing configured printer/address. Verify identity before issuing commands, especially if multiple printers are present. 

## Touch & Mouse
Run the target alignment test separately for local touch and browser mouse. Touch each displayed target accurately. Accept/save each verified alignment only for that input. Retest after changes. Fluidd's mouse and the Goodix touch have independent maps. If wake becomes unreliable, select Never/Do not sleep where offered, then verify physical and remote controls.

## System Info and Power Devices
View firmware, host, MCU, memory and connection information. Power device controls appear when supported by the active API; never assume a named outlet is a printer without checking. 

## Restarts
Restart Guppy refreshes display runtime; Restart Klipper and Firmware Restart disrupt active machine state. Finish any print and all native preloading first. Allow the native services to come ready before retrying.

## Macros
Use the Macros sidebar for the grouped installed macro pack. Read the label/description, enter actual parameter values, then run. A macro can move, heat or change configuration; use the matching procedure. [Complete macro index](../optional/K1Max-Macro-Pack-v1/MACRO_INDEX.txt). 
## Console
Enter exact G-code queries/commands and view firmware messages. Read-only diagnostics such as `CFSC_CUTTER_STATUS` (if installed), `GET_POSITION`, `KMAX_Z_OFFSET_SHOW` and `QUERY_FILAMENT_SENSOR SENSOR=filament_sensor` help establish current state. Never send a command with unknown parameters just because it appears in a log.

## Dryer Monitor
Filament > Dryer Monitor is a **read-only** view of native CFS box temperature and relative humidity. It samples roughly every 15 seconds, retains a bounded one-hour graph and shows gaps/stale readings instead of inventing data. The adjustable RH alert is a display preference, not a heater control. The DB-07 local controls configure material, power and timer; no remote heater, lid bypass or CAN commands are implemented. See [reverse-engineering notes](../docs/Barracuda-U10-historical.txt).

![Dryer](../source/barracuda-u17/previews/35-dryer.png)

## Update Center
The crazy brain opens the update panel. U22 supports Check updates → Install update → confirmation and automatic Guppy/mirror reconnection. See [Update Center](Update-Center.md).

## System Backup (U23)

The new grinning hard drive tile opens USB/internal storage selection, encrypted backup creation, history and Fluidd export. See [System Backup](System-Backup.md) for the verified workflow and limitations.
