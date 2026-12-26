{if max_layer_z <= 270}

G90


G1 Z280 F600


G1 X306.0 F6000


G1 Y305.5 F6000

{endif}


M400


END_PRINT ; Unloads CFS-C filament and turns off heaters and fans
