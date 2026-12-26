; Alliance Electronics - Sick Fish Barracuda

G90
START_PRINT EXTRUDER_TEMP={first_layer_temperature[initial_no_support_extruder]} BED_TEMP={bed_temperature_initial_layer_single}
G90

T{initial_no_support_extruder}
G90
M109 S{first_layer_temperature[initial_no_support_extruder]}
M204 S2000

; Apply saved Z offset
G1 Z3 F3000
KMAX_Z_OFFSET_APPLY

; Nozzle wipe
KMAX_START_WIPE

; Fixed or adaptive purge
KMAX_START_PURGE XMIN={first_layer_print_min[0]} YMIN={first_layer_print_min[1]} XMAX={first_layer_print_max[0]} YMAX={first_layer_print_max[1]}

; Begin printing
G90
M83
G92 E0
