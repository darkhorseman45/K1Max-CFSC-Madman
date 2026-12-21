# Cutter Simple V6 — reviewed legacy installation only
V6 keeps Creality's native cutter and material transport sequence. RIGHT (1) is the normal feed endpoint, LEFT (2) is used in the native cutting sequence. V6 preserves the native RIGHT return and adds an operator-initiated paused-load retry for the exact supported native failure state. It never automatically resumes the print.
 
- Running software: `CFSC_CUTTER_STATUS` and `curl 'http://127.0.0.1:7125/printer/objects/query?cfsc_cutter_guard'`.
- Expected idle empty-path readback: RIGHT=1, cutter filament=0, head filament=False, latch=clear.
- Actual sensor readback is not proof of unobstructed blade clearance. See [the field finding](CUTTER-BLADE-FINDING.md). On two inspected blades the owner reported inadequate pass-through clearance. No claim against every manufactured blade or universal dimensional fix is made.
- The owner's final test configuration uses 37 mm cutter retraction and 6 mm post-switch feed. Do not copy these as universal factory values or use extra feed to overcome a physical restriction.
- The legacy V6 installer requires a reviewed V5 addon and exact native/shim hashes. A stock RC4 install has a different reviewed native driver. V6 is included but remains disabled on a fresh unqualified install. Do not modify the fingerprint allowlist to force installation.

## Existing reviewed V5
With printer idle, unloaded, all CFS checks complete:
```sh
cd /usr/data/Alliance-K1Max-CFSC-Release-RC4/addons/cutter-v6
sha256sum -c SHA256SUMS
python3 install.py check
python3 install.py install
/etc/appetc/init.d/CS55klipper_service restart
```
Wait for all startup checks. Run `python3 install.py status`; version 6 must be active. If already V6, do not reapply or restart. Roll back using `python3 install.py restore` and an idle restart only if the exact backup matches.

## Paused-print recovery (no Klipper restart)
Only after the prior unload completed, the path is clear and the nozzle is already parked safely away from the model:
```gcode
CFSC_RECOVER_LOAD CONFIRM=1
```
Uses the actual last attempted slot. Explicit TNN must agree with it. The print stays paused; verify the loaded slot and sensor readback before choosing Resume. If the macro rejects the state, do not bypass it. This is not recovery from lost motion coordinates or a Klipper restart.

V1/V2 remain historical in docs/guards; V3, V4-R1, V5 exact upgrade packages are under addons/cutter-history. Consult their own prerequisite and rollback instructions only for a matching legacy unit; never apply old guards as normal installation steps.
