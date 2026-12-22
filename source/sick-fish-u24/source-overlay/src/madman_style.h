#pragma once
#include "lvgl/lvgl.h"
#include <cstring>

// Shared visual language from CFS-C / Tip Lab. No input, state or RPC code.
namespace madman {
constexpr uint32_t BLACK=0x08090b, PANEL=0x151b22, GRAPH=0x101418;
constexpr uint32_t BORDER=0x82919e, TEXT=0xf1f4f7, MUTED=0xa8b6c2;
constexpr uint32_t BLUE=0x205b7c, GREEN=0x205b43, AMBER=0x665020, RED=0x802d35;
constexpr uint32_t SELECTED=0x5cc8ff;
inline void surface(lv_obj_t* o,uint32_t color=PANEL,lv_style_selector_t s=LV_PART_MAIN){
    lv_obj_set_style_bg_color(o,lv_color_hex(color),s);
    lv_obj_set_style_bg_opa(o,LV_OPA_COVER,s);
    lv_obj_set_style_text_color(o,lv_color_hex(TEXT),s);
    lv_obj_set_style_radius(o,6,s);
    lv_obj_set_style_shadow_width(o,0,s);
}
inline void section(lv_obj_t* o,uint32_t color=PANEL){
    surface(o,color);
    // Inset outline does not consume content space or change hit targets.
    lv_obj_set_style_outline_width(o,2,0);
    lv_obj_set_style_outline_pad(o,-2,0);
    lv_obj_set_style_outline_color(o,lv_color_hex(BORDER),0);
    lv_obj_set_style_outline_opa(o,LV_OPA_COVER,0);
}
inline void action(lv_obj_t* o,uint32_t color,lv_style_selector_t s=LV_PART_MAIN){
    surface(o,color,s);
    lv_obj_set_style_border_color(o,lv_color_hex(BORDER),s);
    lv_obj_set_style_border_opa(o,LV_OPA_COVER,s);
    lv_obj_set_style_border_post(o,true,s);
}
inline bool eq(const char* a,const char* b){return a&&std::strcmp(a,b)==0;}
inline uint32_t tile_color(const char* t){
    if(eq(t,"Stop")||eq(t,"E-STOP")||eq(t,"Emergency Stop")||eq(t,"Cancel"))return RED;
    if(eq(t,"Resume")||eq(t,"Save")||eq(t,"Save Config")||eq(t,"Apply")||eq(t,"Connect"))return GREEN;
    if(eq(t,"Pause")||eq(t,"Motor Off")||eq(t,"Restart Klipper")||eq(t,"Restart\nFirmware")||
       eq(t,"Restart Screen")||eq(t,"Update Screen")||eq(t,"Reset Z")||eq(t,"Reset PA")||
       eq(t,"Speed Reset")||eq(t,"Flow Reset")||eq(t,"Off"))return AMBER;
    if(eq(t,"Homing")||eq(t,"Filament")||eq(t,"Change Filament")||eq(t,"Manual Extrude")||eq(t,"Extrude")||eq(t,"Print")||eq(t,"Home All")||eq(t,"Home XY")||
       eq(t,"Fine Tune")||eq(t,"Z Offset")||eq(t,"Bed Mesh")||eq(t,"Input Shaper")||
       eq(t,"Belts/Shake")||eq(t,"Calibrate")||eq(t,"Start"))return BLUE;
    return PANEL;
}
inline void tile(lv_obj_t* o,const char* label){
    action(o,tile_color(label));
    // Press/focus and disabled appearances are separate from the normal palette.
    lv_obj_set_style_border_color(o,lv_color_hex(SELECTED),LV_STATE_PRESSED);
    lv_obj_set_style_border_color(o,lv_color_hex(SELECTED),LV_STATE_FOCUS_KEY);
    lv_obj_set_style_bg_color(o,lv_color_hex(0x232e38),LV_STATE_PRESSED);
    lv_obj_set_style_bg_color(o,lv_color_hex(0x272c30),LV_STATE_DISABLED);
    lv_obj_set_style_border_color(o,lv_color_hex(0x65727d),LV_STATE_DISABLED);
}
}
