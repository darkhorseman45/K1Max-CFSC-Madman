START_PRINT EXTRUDER_TEMP=[nozzle_temperature_initial_layer] BED_TEMP=[bed_temperature_initial_layer_single]
T[initial_no_support_extruder]
M109 S[nozzle_temperature_initial_layer]

M204 S2000

; --- Clean 85mm 4-Pass Prime Line ---
G90 ; Absolute positioning
M82 ; Absolute extrusion mode (60mm total)
G92 E0 ; Reset extruder
G1 Z3.00 F3000 ; Safe Z clearance
KMAX_Z_OFFSET_APPLY ; Apply permanently saved Guppy Z offset
G1 X15.00 Y5.00 Z0.28 F6000 ; Move to front-left start position
G1 X100.00 Y5.00 E15.0 F600 ; Pass 1: 85mm left-to-right
G1 Y5.40 F6000 ; Step over 0.4mm in Y
G1 X15.00 Y5.40 E30.0 F600 ; Pass 2: 85mm right-to-left
G1 Y5.80 F6000 ; Step over 0.4mm in Y
G1 X100.00 Y5.80 E45.0 F600 ; Pass 3: 85mm left-to-right
G1 Y6.20 F6000 ; Step over 0.4mm in Y
G1 X15.00 Y6.20 E60.0 F600 ; Pass 4: 85mm right-to-left
G1 E59.40 F1800 ; Quick 0.6mm retraction
G1 Z2.00 F3000 ; Lift nozzle before moving to print
G92 E0 ; Reset extruder for print start
