# Tune hub

[Wiki Home](Home.md)

![Tune hub](../source/barracuda-u17/previews/07-tuning.png)

## Z Offset
Select Z Offset, home and run the paper test at the verified safe point. Use small steps to adjust the paper drag and verify with a first-layer test. Save the result to persistent variables. The paper screen retains wake protection. Button directions represent nozzle-to-bed clearance; on K1 Max the bed itself moves in Z. Do not guess the sign or copy another printer's offset.

For a known verified **positive 0.060 mm** on a particular machine, with the macro pack installed and while idle:

```gcode
KMAX_Z_OFFSET_SHOW
KMAX_Z_OFFSET_SET CONFIRM=1 VALUE=0.060
```

If a running print already has a verified live offset and only persistence is needed, `SAVE_VARIABLE VARIABLE=k1_paper_offset VALUE=0.060` stores that verified value; it does not change live Z. Do not blindly apply an additional offset or run a paper test mid-print. Put `KMAX_Z_OFFSET_APPLY` once after the native START_PRINT and initial tool selection, final nozzle temperature and safe Z lift, before the prime line. Do not duplicate an existing offset application. 

![Z offset](../source/barracuda-u17/previews/08-zoffset.png)

## Other tuning controls
| Panel | Use |
|---|---|
| Bed Mesh | View mesh; run native mesh calibration while idle/homed when required. Keep the native adaptive mesh workflow rather than duplicating probing. |
| Fine Tune | Adjust the live speed/flow factors and supported tuning values. These may be temporary; note the initial values and restore if needed. |
| Homing | Axis homing and move controls; check physical clearance. |
| Input Shaper | Use the native resonance calibration and inspect results before committing a new config. |
| Belts / Shake | Native supported belt/resonance measurements; observe physical behavior. |
| Limits | Edit exposed speed/acceleration/velocity constraints only within the tested machine envelope. |
| TMC Autotune | Conditional driver tuning; do not change unsupported currents/models. |
| TMC Metrics | Read current available driver status/diagnostic data; absent values mean unsupported or unavailable, not zero. |

Save operations may require a firmware restart. Only do these procedures while idle and unheated where appropriate. Native object availability determines which tiles are enabled.
