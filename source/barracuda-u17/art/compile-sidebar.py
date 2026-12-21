"""Compile six pre-sized PNGs as LVGL true-color alpha (BGRA) resources."""
from pathlib import Path
from PIL import Image
HERE=Path(__file__).resolve().parent
out=HERE.parent/'source-overlay/assets/alliance_sidebar.c'
with out.open('w') as dst:
    dst.write('/* Original Alliance Electronics sidebar mascot art, BGRA. */\n#include "lvgl/lvgl.h"\n#if LV_COLOR_DEPTH != 32\n#error "Sidebar assets require 32-bit color"\n#endif\n')
    for n in ('home','filament','tune','macros','console','system'):
        im=Image.open(HERE/'sprites'/f'{n}.png').convert('RGBA')
        assert im.size==(46,46)
        raw=bytes(v for r,g,b,a in im.getdata() for v in (b,g,r,a))
        dst.write(f'static const LV_ATTRIBUTE_MEM_ALIGN uint8_t sidebar_{n}_map[] = {{\n')
        for i in range(0,len(raw),32):
            dst.write('  '+','.join(f'0x{x:02x}' for x in raw[i:i+32])+',\n')
        dst.write('};\n')
        dst.write(f'const lv_img_dsc_t sidebar_{n} = {{.header.cf=LV_IMG_CF_TRUE_COLOR_ALPHA,.header.always_zero=0,.header.reserved=0,.header.w=46,.header.h=46,.data_size=sizeof(sidebar_{n}_map),.data=sidebar_{n}_map}};\n')
