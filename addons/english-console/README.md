# Alliance Electronics — English CFS-C Console (U17)

For the exact Alliance Electronics Barracuda U17 build included in RC4. This optional
display-only add-on translates known native Chinese CFS-C diagnostic messages in
the Guppy console (including its Fluidd remote mirror) and rendered Fluidd text.

**It does not modify the native CFS-C driver, cutter functions, movement, retraction,
filament calibration, macros, error codes, Moonraker responses, or Klipper logs.**
Unknown messages remain unchanged. The Creality stock touchscreen and log files are
not localized. Native position numbers remain unchanged; no inferred endpoint labels
are substituted for reported numbers.

## Install

Extract the add-on on your PC, upload the entire folder to `/usr/data` on your
printer, then run these commands over root SSH while the printer is idle:

```sh
cd /usr/data/Alliance-CFSC-English-Console-U17
python3 install.py check
python3 install.py install
python3 install.py status
```

For an extracted RC4 release, instead enter its `addons/english-console` directory
and execute the same three Python commands after completing the regular RC4 install.
Both passive and permanent root setups use the same add-on. This add-on is deliberately
opt-in so the previously validated base release remains identical.

Only Guppy is stopped and restarted if it was already running. No Klipper restart is
performed. Reload Fluidd (Ctrl+F5) and close/reopen the OrcaSlicer Device tab if needed.

## Verify

In the Guppy or Fluidd console, issue the read-only diagnostic command
`KMAX_CFS_STATUS` (when the RC macro pack is installed).
For example, the native response `切刀耗材传感器状态:0` appears as
`Cutter filament sensor status:0`; `切刀电机位置状态:1` appears as
`Cutter motor position status:1`. These are example numbers, not required results.
Native codes such as FS5007 remain exactly as supplied by Creality.

## Restore

```sh
python3 install.py restore
```

Restores the original U17 binary and removes the appended translation from both
Fluidd scripts. Backups are in
`/usr/data/GuppyScreen-CFS-C-FB1-Boot/english-console-u17-backup`.
Restore before installing a subsequent upgrade requiring the original U17 binary
checksum; recheck add-on compatibility before reinstalling. Fluidd-only updates that
reapply the current Update Center template retain the browser translation.

## Implementation and verification

The only Guppy compilation change is in `src/console_panel.cpp`: render a translated
copy of incoming console text. The native internal response parser, including the
Chinese cutter position string used for sensor readback, is unchanged. The web
translation operates on rendered text nodes, not the WebSocket or API data.

The source dictionary and generator, the console source patch, and the checksum-bound
streaming binary delta are included. The original U17 binary is the required delta base.
The C++ and JavaScript renderers and exact binary reconstruction were checked on the
build host. A real printer installation is still to be verified.
